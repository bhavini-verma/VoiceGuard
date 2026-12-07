import os
import sys
import argparse
import glob
import traceback
import pandas as pd
import numpy as np
import librosa
import torch
from tqdm import tqdm
from transformers import Wav2Vec2Processor, Wav2Vec2Model

# Add voiceguard_repo src to path to import the bio feature logic
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import extract_bio

def main():
    parser = argparse.ArgumentParser(description="Extract Wav2Vec2 + Bio features from OTA audio")
    parser.add_argument("--input_dir", required=True, help="Directory with audio files")
    parser.add_argument("--output_csv", required=True, help="Output CSV path")
    parser.add_argument("--label", type=int, required=True, help="0 for Genuine, 1 for Fake")
    parser.add_argument("--batch_size", type=int, default=8)
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device}")
    
    print("Loading Wav2Vec2 Model...")
    processor = Wav2Vec2Processor.from_pretrained("facebook/wav2vec2-base")
    model = Wav2Vec2Model.from_pretrained("facebook/wav2vec2-base", use_safetensors=True).to(device)
    model.eval()

    # Find audio files
    audio_files = []
    for ext in ["*.wav", "*.flac", "*.m4a"]:
        audio_files.extend(glob.glob(os.path.join(args.input_dir, "**", ext), recursive=True))

    if not audio_files:
        print(f"No audio files found in {args.input_dir}")
        return

    print(f"Found {len(audio_files)} files. Target label: {args.label}")
    
    os.makedirs(os.path.dirname(args.output_csv), exist_ok=True)
    
    processed_files = set()
    if os.path.exists(args.output_csv):
        try:
            existing_df = pd.read_csv(args.output_csv, usecols=['Filename'])
            processed_files = set(existing_df['Filename'].tolist())
            print(f"Resuming... already processed {len(processed_files)} files.")
        except Exception as e:
            print(f"Error reading existing CSV: {e}")

    audio_files = [f for f in audio_files if os.path.basename(f) not in processed_files]
    print(f"Remaining files to process: {len(audio_files)}")

    if not audio_files:
        return

    # Process in batches
    for i in tqdm(range(0, len(audio_files), args.batch_size), desc="Extracting Features"):
        batch_paths = audio_files[i:i+args.batch_size]
        batch_audio = []
        batch_meta = []
        batch_bio = []

        for file_path in batch_paths:
            try:
                # Load with librosa
                y, sr = librosa.load(file_path, sr=16000, mono=True)
                
                # Check validity
                if len(y) / sr < 1.0 or np.max(np.abs(y)) < 1e-4:
                    continue
                
                # DO NOT apply simulate_phone_codec here!
                
                # Extract 101 bio features using original repo logic
                bio_feats = extract_bio.extract_bio_features_chunk(y, 16000)
                
                # Append only if bio extraction succeeds
                batch_bio.append(bio_feats)
                batch_audio.append(y)
                batch_meta.append({'Filename': os.path.basename(file_path), 'Label': args.label})
                
            except Exception as e:
                continue

        if not batch_audio:
            continue

        try:
            # Extract Deep Features
            inputs = processor(batch_audio, sampling_rate=16000, return_tensors="pt", padding=True)
            inputs = {k: v.to(device) for k, v in inputs.items()}
            
            with torch.no_grad():
                outputs = model(**inputs)
                
            hidden_states = outputs.last_hidden_state
            pooled_features = torch.mean(hidden_states, dim=1).cpu().numpy()
            
            # Combine everything
            batch_results = []
            for j in range(len(batch_meta)):
                feats = batch_meta[j]
                
                # Add deep features
                for k in range(pooled_features.shape[1]):
                    feats[f'Deep_{k}'] = float(pooled_features[j, k])
                    
                # Add bio features
                feats.update(batch_bio[j])
                
                batch_results.append(feats)
                
            # Append to CSV
            df = pd.DataFrame(batch_results)
            cols = ['Filename', 'Label'] + [c for c in df.columns if c not in ['Filename', 'Label']]
            df = df[cols]
            
            df.to_csv(args.output_csv, mode='a', header=not os.path.exists(args.output_csv), index=False)
            
        except Exception as e:
            print(f"\nError processing batch: {e}")
            traceback.print_exc()

if __name__ == "__main__":
    main()

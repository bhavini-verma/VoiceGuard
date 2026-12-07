import os
import json
import librosa
import soundfile as sf
import argparse

def split_ota_recording(audio_path, timestamps_json_path, output_dir):
    """
    Splits a long continuous OTA recording back into its individual clips
    based on the original timestamps.
    """
    print(f"Loading long recording: {audio_path}")
    try:
        y, sr = librosa.load(audio_path, sr=16000)
    except Exception as e:
        print(f"Error loading audio: {e}")
        return

    print(f"Loading timestamps from: {timestamps_json_path}")
    try:
        with open(timestamps_json_path, 'r') as f:
            metadata = json.load(f)
    except Exception as e:
        print(f"Error loading JSON: {e}")
        return

    os.makedirs(output_dir, exist_ok=True)
    
    clips = metadata.get('clips', [])
    if not clips:
        if isinstance(metadata, list):
            clips = metadata
        else:
            print("Could not find 'clips' array in the JSON file.")
            return
            
    print(f"Found {len(clips)} clip timestamps. Splitting...")
    
    count = 0
    for i, clip in enumerate(clips):
        start_time = clip.get('start_time', 0.0)
        end_time = clip.get('end_time', 0.0)
        original_name = clip.get('original_file', f'clip_{i+1:02d}.wav')
        
        start_sample = int(start_time * sr)
        end_sample = int(end_time * sr)
        
        if start_sample >= len(y):
            print(f"Warning: Start time {start_time}s for {original_name} is beyond the audio length ({len(y)/sr:.2f}s).")
            continue
            
        end_sample = min(end_sample, len(y))
        
        y_clip = y[start_sample:end_sample]
        
        out_name = f"OTA_{os.path.basename(original_name)}"
        if not out_name.endswith('.wav'):
            out_name += '.wav'
            
        out_path = os.path.join(output_dir, out_name)
        sf.write(out_path, y_clip, sr)
        print(f"[{i+1}/{len(clips)}] Saved {out_name} (Duration: {len(y_clip)/sr:.2f}s)")
        count += 1
        
    print(f"\nSuccess! Extracted {count} OTA clips to: {output_dir}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Split long OTA recording back into clips.")
    parser.add_argument("--audio", type=str, required=True, help="Path to the long recorded OTA audio file (.wav/.mp3)")
    parser.add_argument("--timestamps", type=str, required=True, help="Path to the JSON file containing timestamps")
    parser.add_argument("--out_dir", type=str, default="./split_ota_clips", help="Directory to save the split clips")
    
    args = parser.parse_args()
    split_ota_recording(args.audio, args.timestamps, args.out_dir)

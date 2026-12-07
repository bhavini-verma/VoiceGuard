import os
import shutil
import pandas as pd
import numpy as np
import librosa
from scipy.signal import butter, lfilter
import torch
from transformers import Wav2Vec2Processor, Wav2Vec2Model
import warnings
warnings.filterwarnings('ignore')

from extract_bio import extract_bio_features

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FEAT_DIR = os.path.join(BASE_DIR, 'features')
DATA_DIR = os.path.join(BASE_DIR, 'data')

BIO_CSV = os.path.join(FEAT_DIR, 'bio_features.csv')
DEEP_CSV = os.path.join(FEAT_DIR, 'deep_features.csv')

print("1. Backing up CSVs...")
shutil.copy(BIO_CSV, BIO_CSV.replace('.csv', '_BACKUP.csv'))
shutil.copy(DEEP_CSV, DEEP_CSV.replace('.csv', '_BACKUP.csv'))

print("2. Identifying outliers to remove...")
real_mp3s = [f for f in os.listdir(os.path.join(DATA_DIR, '1_genuine', 'English Real')) if f.endswith('.mp3')]
fake_mp3s = [f for f in os.listdir(os.path.join(DATA_DIR, '2_synthetic', 'English Fake (Elevenlabs)')) if f.endswith('.mp3')]
outliers_to_remove = set(real_mp3s + fake_mp3s)

df_bio = pd.read_csv(BIO_CSV)
df_deep = pd.read_csv(DEEP_CSV)

print(f"Original Bio rows: {len(df_bio)}, Deep rows: {len(df_deep)}")

# Remove outliers
df_bio = df_bio[~df_bio['Filename'].isin(outliers_to_remove)]
df_deep = df_deep[~df_deep['Filename'].isin(outliers_to_remove)]

print(f"Cleaned Bio rows: {len(df_bio)}, Deep rows: {len(df_deep)}")

print("3. Finding missing chunks...")
real_chunk_dir = os.path.join(DATA_DIR, '1_genuine', 'english_real_chunked')
fake_chunk_dir = os.path.join(DATA_DIR, '2_synthetic', 'english_fake_chunked')

all_chunks = []
if os.path.exists(real_chunk_dir):
    for f in os.listdir(real_chunk_dir):
        if f.endswith('.wav'): all_chunks.append({'path': os.path.join(real_chunk_dir, f), 'label': 0, 'file': f})
if os.path.exists(fake_chunk_dir):
    for f in os.listdir(fake_chunk_dir):
        if f.endswith('.wav'): all_chunks.append({'path': os.path.join(fake_chunk_dir, f), 'label': 1, 'file': f})

existing_in_csv = set(df_bio['Filename'].tolist())
missing_chunks = [c for c in all_chunks if c['file'] not in existing_in_csv]

print(f"Total chunks missing from CSV: {len(missing_chunks)}")

if len(missing_chunks) > 0:
    print("4. Initializing Deep Learning Model for Deep feature extraction...")
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    from transformers import Wav2Vec2FeatureExtractor
    model_path = os.path.join(BASE_DIR, 'models', 'indicwav2vec-hindi')
    processor = Wav2Vec2FeatureExtractor.from_pretrained(model_path, local_files_only=True)
    model = Wav2Vec2Model.from_pretrained(model_path, use_safetensors=True, output_hidden_states=True, local_files_only=True).to(device)
    model.eval()
    
    b_lp, a_lp = butter(4, 4000.0 / (16000.0 / 2.0), btype='low')
    MAX_SAMPLES = 10 * 16000
    
    def extract_deep(file_path):
        y, sr = librosa.load(file_path, sr=16000, mono=True)
        y_clean = y[:MAX_SAMPLES].astype(np.float32)
        y_degraded = lfilter(b_lp, a_lp, y_clean).astype(np.float32)
        
        def run_pass(audio):
            inp = processor([audio], sampling_rate=16000, return_tensors='pt', padding=True)
            inp = {k: v.to(device) for k, v in inp.items()}
            with torch.no_grad():
                out = model(**inp, output_hidden_states=True)
            h12 = out.hidden_states[12]
            mean = torch.mean(h12, dim=1).float().cpu().numpy()[0]
            std = torch.std(h12, dim=1).float().cpu().numpy()[0]
            return np.concatenate([mean, std])
            
        return np.concatenate([run_pass(y_clean), run_pass(y_degraded)])

    print("5. Extracting Missing Features...")
    new_bio_rows = []
    new_deep_rows = []
    
    import time
    start = time.time()
    for i, c in enumerate(missing_chunks):
        if i % 10 == 0:
            print(f"Processing {i}/{len(missing_chunks)}... ({(time.time()-start):.1f}s)")
            
        b_feats = extract_bio_features(c['path'])
        if b_feats is not None:
            b_row = {'Filename': c['file'], 'Label': c['label']}
            b_row.update(b_feats)
            
            try:
                d_feats = extract_deep(c['path'])
                d_row = {'Filename': c['file'], 'Label': c['label']}
                for k in range(4096):
                    d_row[f'Deep_{k}'] = float(d_feats[k])
                    
                new_bio_rows.append(b_row)
                new_deep_rows.append(d_row)
            except Exception as e:
                print(f"Error extracting deep features for {c['file']}: {e}")
            
    print("6. Saving updated CSVs...")
    if new_bio_rows:
        df_bio = pd.concat([df_bio, pd.DataFrame(new_bio_rows)], ignore_index=True)
        df_deep = pd.concat([df_deep, pd.DataFrame(new_deep_rows)], ignore_index=True)
        
    df_bio.to_csv(BIO_CSV, index=False)
    df_deep.to_csv(DEEP_CSV, index=False)
    
print(f"Final Bio rows: {len(df_bio)}, Deep rows: {len(df_deep)}")
print("REPAIR COMPLETE!")

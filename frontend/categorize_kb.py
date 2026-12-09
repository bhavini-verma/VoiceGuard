import json
import os

# kb_data.json sits next to this script in frontend/
kb_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kb_data.json")

with open(kb_path, 'r', encoding='utf-8') as f:
    flat_data = json.load(f)

# The frontend expects an array of categories, each with an 'articles' array
categorized_data = [
    {
        "category": "architecture",
        "label": "System Architecture",
        "articles": []
    },
    {
        "category": "features",
        "label": "Feature Engineering",
        "articles": []
    },
    {
        "category": "sop",
        "label": "Procedures",
        "articles": []
    }
]

for item in flat_data:
    # If it's already categorized (to be safe if run twice), skip
    if "articles" in item:
        continue
        
    q = item["q"].lower()
    if "sop" in q or "bank" in q:
        if "sop" in q:
            item["isSop"] = True
            item["steps"] = [
                "Verify customer identity via OTP/Video KYC",
                "Freeze suspicious transactions",
                "Escalate to Fraud Investigation Cell"
            ]
        categorized_data[2]["articles"].append(item)
    elif "jitter" in q or "shimmer" in q or "mfcc" in q or "hnr" in q or "bio" in q:
        categorized_data[1]["articles"].append(item)
    else:
        categorized_data[0]["articles"].append(item)

# Only overwrite if we actually had flat data
if "articles" not in flat_data[0]:
    with open(kb_path, 'w', encoding='utf-8') as f:
        json.dump(categorized_data, f, indent=4)
    print("Successfully categorized kb_data.json")
else:
    print("Already categorized")

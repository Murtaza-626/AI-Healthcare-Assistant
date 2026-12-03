"""
symptom_labels.py
Display labels for the 132 symptom columns the model was trained on.

The column names in Training.csv are machine readable, not patient readable.
This module turns each one into an English label for the intake checkboxes and
supplies an Urdu label where a standard medical term exists. Symptoms without
an Urdu entry fall back to their English label, so the list is always complete
and new Urdu terms can be added here without touching any other file.
"""
import re

# Urdu terms for the symptoms a patient is most likely to report.
# Keys must match the column names in artifacts/symptom_features.json exactly.
URDU_LABELS = {
    "itching": "خارش",
    "skin_rash": "جلد پر دانے",
    "continuous_sneezing": "مسلسل چھینکیں",
    "shivering": "کپکپی",
    "chills": "ٹھنڈ لگنا",
    "joint_pain": "جوڑوں کا درد",
    "stomach_pain": "پیٹ میں درد",
    "acidity": "تیزابیت",
    "ulcers_on_tongue": "زبان پر چھالے",
    "vomiting": "قے",
    "burning_micturition": "پیشاب میں جلن",
    "fatigue": "تھکن",
    "weight_gain": "وزن میں اضافہ",
    "anxiety": "بے چینی اور گھبراہٹ",
    "cold_hands_and_feets": "ہاتھ پاؤں ٹھنڈے رہنا",
    "mood_swings": "مزاج کا بدلنا",
    "weight_loss": "وزن میں کمی",
    "restlessness": "بے قراری",
    "lethargy": "سستی",
    "patches_in_throat": "گلے میں چھالے",
    "cough": "کھانسی",
    "high_fever": "تیز بخار",
    "sunken_eyes": "آنکھیں اندر دھنسنا",
    "breathlessness": "سانس کی تنگی",
    "sweating": "پسینہ آنا",
    "dehydration": "پانی کی کمی",
    "indigestion": "بدہضمی",
    "headache": "سر درد",
    "yellowish_skin": "جلد کا پیلا پن",
    "dark_urine": "گہرے رنگ کا پیشاب",
    "nausea": "متلی",
    "loss_of_appetite": "بھوک کی کمی",
    "pain_behind_the_eyes": "آنکھوں کے پیچھے درد",
    "back_pain": "کمر کا درد",
    "constipation": "قبض",
    "abdominal_pain": "پیٹ کا درد",
    "diarrhoea": "دست",
    "mild_fever": "ہلکا بخار",
    "yellow_urine": "پیلا پیشاب",
    "yellowing_of_eyes": "آنکھوں کا پیلا پن",
    "swelling_of_stomach": "پیٹ کی سوجن",
    "swelled_lymph_nodes": "غدود کی سوجن",
    "malaise": "جسم میں بے چینی",
    "blurred_and_distorted_vision": "دھندلا نظر آنا",
    "phlegm": "بلغم",
    "throat_irritation": "گلے میں خراش",
    "redness_of_eyes": "آنکھوں کی سرخی",
    "sinus_pressure": "ناک کی ہڈی کا دباؤ",
    "runny_nose": "ناک بہنا",
    "congestion": "ناک بند ہونا",
    "chest_pain": "سینے میں درد",
    "weakness_in_limbs": "ہاتھ پاؤں میں کمزوری",
    "fast_heart_rate": "دل کی تیز دھڑکن",
    "bloody_stool": "پاخانے میں خون",
    "neck_pain": "گردن کا درد",
    "dizziness": "چکر آنا",
    "cramps": "پیٹ میں مروڑ",
    "bruising": "جسم پر نیل پڑنا",
    "obesity": "موٹاپا",
    "swollen_legs": "ٹانگوں کی سوجن",
    "puffy_face_and_eyes": "چہرے اور آنکھوں کی سوجن",
    "enlarged_thyroid": "گلے کے غدود کا بڑھ جانا",
    "brittle_nails": "ناخن ٹوٹنا",
    "excessive_hunger": "بہت زیادہ بھوک",
    "slurred_speech": "بات کرنے میں لڑکھڑانا",
    "knee_pain": "گھٹنے کا درد",
    "hip_joint_pain": "کولہے کے جوڑ کا درد",
    "muscle_weakness": "پٹھوں کی کمزوری",
    "stiff_neck": "گردن میں اکڑن",
    "swelling_joints": "جوڑوں کی سوجن",
    "movement_stiffness": "حرکت میں اکڑن",
    "loss_of_balance": "توازن کا بگڑنا",
    "loss_of_smell": "سونگھنے کی حس کا خاتمہ",
    "bladder_discomfort": "مثانے میں تکلیف",
    "continuous_feel_of_urine": "مسلسل پیشاب کا احساس",
    "internal_itching": "اندرونی خارش",
    "depression": "افسردگی",
    "irritability": "چڑچڑاپن",
    "muscle_pain": "پٹھوں کا درد",
    "red_spots_over_body": "جسم پر سرخ دھبے",
    "belly_pain": "پیٹ کا درد",
    "abnormal_menstruation": "ماہواری میں بے ترتیبی",
    "watering_from_eyes": "آنکھوں سے پانی آنا",
    "increased_appetite": "بھوک میں اضافہ",
    "polyuria": "بار بار پیشاب آنا",
    "mucoid_sputum": "لعاب دار بلغم",
    "lack_of_concentration": "توجہ کی کمی",
    "visual_disturbances": "بینائی میں خرابی",
    "blood_in_sputum": "بلغم میں خون",
    "palpitations": "دل کی دھڑکن کا بڑھنا",
    "painful_walking": "چلنے میں درد",
    "pus_filled_pimples": "پیپ والے دانے",
    "blackheads": "کیل مہاسے",
    "skin_peeling": "جلد اترنا",
    "small_dents_in_nails": "ناخنوں میں گڑھے",
    "inflammatory_nails": "ناخنوں کی سوزش",
    "blister": "آبلہ",
    "red_sore_around_nose": "ناک کے گرد سرخ زخم",
    "yellow_crust_ooze": "زرد پیپ کا رسنا",
}


def english_label(feature_name: str) -> str:
    """Turn a column name into a readable English label.

    Handles the stray spaces and the duplicate column suffix that exist in the
    dataset, for example "spotting_ urination" and "fluid_overload.1".
    """
    text = re.sub(r"\.\d+$", "", feature_name)      # drop the .1 duplicate marker
    text = text.replace("_", " ")
    text = " ".join(text.split())                   # collapse the stray spaces
    return text[:1].upper() + text[1:]


def build_symptom_list(feature_names: list[str]) -> list[dict]:
    """Return one entry per symptom, kept in the trained feature order.

    The index is included so the frontend can build the binary vector itself
    without having to guess the column order.
    """
    return [
        {
            "index": index,
            "name": name,
            "label_en": english_label(name),
            "label_ur": URDU_LABELS.get(name, english_label(name)),
            "has_urdu": name in URDU_LABELS,
        }
        for index, name in enumerate(feature_names)
    ]

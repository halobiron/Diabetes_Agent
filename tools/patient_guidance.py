"""Source-backed reference displays.

Reference bands explain BMI and blood pressure, not model probability or diagnoses.
"""

BMI_SOURCE = {
    "title": "Bộ Y tế, Quyết định 2892/QĐ-BYT (2022)",
    "url": "https://hoatieu.vn/phap-luat/quyet-dinh-2892-qd-byt-2022-tai-lieu-chuyen-mon-huong-dan-chan-doan-dieu-tri-benh-beo-phi-217088",
}
# WHO cut-offs for Asian adults, as adopted by the Vietnamese Ministry of Health (Table 4.1).
UNDERWEIGHT_BMI = 18.5
OVERWEIGHT_BMI = 23
BP_SOURCE = {
    "title": "AHA — Blood pressure readings",
    "url": "https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings",
}


def _band(start, end, label, tone):
    return {"min": start, "max": end, "label": label, "tone": tone}


def _scale(key, title, unit, value, bounds, bands, note, sources):
    active = next(
        (
            b
            for b in bands
            if value is not None
            and (b["min"] is None or value >= b["min"])
            and (b["max"] is None or value < b["max"])
        ),
        None,
    )
    return {
        "key": key,
        "title": title,
        "unit": unit,
        "value": value,
        "display_min": bounds[0],
        "display_max": bounds[1],
        "bands": bands,
        "status": active["label"]
        if active
        else ("Chưa có số đo" if value is None else "Chưa phân vùng"),
        "tone": active["tone"] if active else "neutral",
        "note": note,
        "sources": sources,
    }


def measurement_scales(patient):
    age = patient.get("age") or 0
    bmi_bands = (
        [
            _band(None, UNDERWEIGHT_BMI, "Thiếu cân", "warning"),
            _band(UNDERWEIGHT_BMI, OVERWEIGHT_BMI, "Bình thường", "success"),
            _band(OVERWEIGHT_BMI, 25, "Thừa cân", "warning"),
            _band(25, 30, "Béo phì độ I", "danger"),
            _band(30, None, "Béo phì độ II", "danger"),
        ]
        if age >= 20
        else []
    )
    bmi = _scale(
        "bmi",
        "Chỉ số BMI",
        "kg/m²",
        patient.get("bmi"),
        (10, 45),
        bmi_bands,
        "Phân nhóm của Bộ Y tế, theo tiêu chuẩn WHO cho người châu Á, áp dụng từ 20 tuổi; BMI là chỉ số sàng lọc, không phải mục tiêu cân nặng cá nhân."
        if age >= 20
        else "Không áp dụng thang BMI người lớn cho người dưới 20 tuổi; cần đánh giá theo tuổi và giới.",
        [BMI_SOURCE],
    )
    bp_bands = [
        _band(None, 120, "Tâm thu dưới 120", "neutral"),
        _band(120, 130, "Tâm thu 120–129", "warning"),
        _band(130, 140, "Tâm thu 130–139", "warning"),
        _band(140, 180, "Tâm thu 140–179", "danger"),
        _band(180, None, "Tâm thu từ 180", "danger"),
    ]
    bp = _scale(
        "bp",
        "Huyết áp tâm thu",
        "mmHg",
        patient.get("bp"),
        (60, 220),
        bp_bands,
        "Chỉ có số tâm thu: chưa đủ phân loại huyết áp, cần cả số tâm trương. Mốc ≥180 là ngưỡng cảnh báo của dự án; AHA nêu mức nghiêm trọng >180.",
        [BP_SOURCE],
    )
    return [bmi, bp]

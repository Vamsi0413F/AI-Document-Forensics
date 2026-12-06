from typing import Dict, Any, List


def evaluate_risk_and_hypotheses(
    evidence_items: List[Dict[str, Any]],
    content_result: Dict[str, Any],
    formatting_result: Dict[str, Any],
    metadata_result: Dict[str, Any],
    visual_result: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Evaluates cumulative risk, categories summary, tampering hypotheses,
    origin indicators, and manual verification recommendations.
    """
    # 1. Finding counts by severity
    high_findings = [e for e in evidence_items if e["severity"] == "HIGH"]
    med_findings = [e for e in evidence_items if e["severity"] in ["MEDIUM", "ELEVATED"]]
    low_findings = [e for e in evidence_items if e["severity"] == "LOW"]

    total_findings = len(evidence_items)
    high_count = len(high_findings)
    med_count = len(med_findings)
    low_count = len(low_findings)

    # 2. Overall Severity determination
    if high_count >= 1:
        overall_severity = "HIGH"
    elif med_count >= 1:
        overall_severity = "ELEVATED"
    elif low_count >= 1:
        overall_severity = "LOW"
    else:
        overall_severity = "LOW"

    # 3. Checks coverage
    raw_completed = (
        content_result.get("checks_performed", 0)
        + formatting_result.get("checks_performed", 0)
        + metadata_result.get("checks_performed", 0)
        + visual_result.get("checks_performed", 0)
    )
    checks_total = 10
    checks_completed = min(max(raw_completed, 1), checks_total)

    # 4. Categories breakdown computed from merged evidence so counts always match Evidence list
    def _cat_summary(cat_key: str) -> Dict[str, Any]:
        cat_items = [e for e in evidence_items if e.get("category") == cat_key]
        if any(e.get("severity") == "HIGH" for e in cat_items):
            sev = "HIGH"
        elif any(e.get("severity") in ["MEDIUM", "ELEVATED"] for e in cat_items):
            sev = "ELEVATED"
        elif cat_items:
            sev = "LOW"
        else:
            sev = "CLEAN"
        return {"severity": sev, "findings": len(cat_items)}

    categories_dict = {
        "content": _cat_summary("content"),
        "format": _cat_summary("format"),
        "metadata": _cat_summary("metadata"),
        "visual": _cat_summary("visual"),
    }

    # 5. Tampering Hypotheses generation (connected directly to evidence IDs)
    hypotheses = []

    # Text Alteration
    text_evidence = [e["id"] for e in evidence_items if e["category"] in ["content", "format"]]
    if text_evidence:
        h_sev = "HIGH" if any(e["severity"] == "HIGH" for e in evidence_items if e["id"] in text_evidence) else "ELEVATED"
        hypotheses.append({
            "title": "Possible Text Alteration",
            "severity": h_sev,
            "evidence": text_evidence[:3]
        })

    # Image Manipulation
    vis_evidence = [e["id"] for e in evidence_items if e["category"] == "visual"]
    if vis_evidence:
        h_sev = "HIGH" if any(e["severity"] == "HIGH" for e in evidence_items if e["id"] in vis_evidence) else "ELEVATED"
        hypotheses.append({
            "title": "Possible Image Manipulation",
            "severity": h_sev,
            "evidence": vis_evidence[:3]
        })

    # Metadata Modification
    meta_evidence = [e["id"] for e in evidence_items if e["category"] == "metadata"]
    if meta_evidence:
        h_sev = "HIGH" if any(e["severity"] == "HIGH" for e in evidence_items if e["id"] in meta_evidence) else "LOW"
        hypotheses.append({
            "title": "Possible Metadata Modification",
            "severity": h_sev,
            "evidence": meta_evidence[:3]
        })

    # Layout Manipulation
    fmt_evidence = [e["id"] for e in evidence_items if e["category"] == "format"]
    if fmt_evidence and not any(h["title"] == "Possible Layout Manipulation" for h in hypotheses):
        hypotheses.append({
            "title": "Possible Layout Manipulation",
            "severity": "ELEVATED" if high_count > 0 else "LOW",
            "evidence": fmt_evidence[:2]
        })

    # 6. Origin Indicators
    def _matches_any(ev: Dict[str, Any], keywords: List[str]) -> bool:
        haystack = " ".join([
            str(ev.get("internal_id", "")),
            str(ev.get("title", "")),
            str(ev.get("description", "")),
        ]).upper()
        return any(kw in haystack for kw in keywords)

    has_ai_flags = any(
        _matches_any(e, ["HOMOGLYPH", "HIDDEN_TEXT", "OFF-CANVAS", "ZERO-WIDTH"])
        for e in evidence_items
    )
    synthetic_ai_status = "POSSIBLE" if has_ai_flags else "NOT DETECTED"

    has_image_manip = any(
        e.get("category") == "visual"
        or _matches_any(e, ["META_EDIT_TOOL", "EDITING SOFTWARE", "PHOTOSHOP", "CANVA", "GIMP", "SEJDA"])
        for e in evidence_items
    )
    if high_count >= 1 and has_image_manip:
        img_manip_status = "DETECTED"
    elif med_count >= 1 and has_image_manip:
        img_manip_status = "POSSIBLE"
    else:
        img_manip_status = "NOT DETECTED"

    origin_indicators = {
        "synthetic_ai": synthetic_ai_status,
        "image_manipulation": img_manip_status,
    }

    # 7. Manual Verification Recommendations
    recommendations = [
        "Verify suspicious date / number",
        "Inspect highlighted regions",
        "Compare with trusted source if available",
        "Verify with issuing authority",
    ]
    if meta_evidence:
        recommendations.append("Inspect creation and modification dates against official records")
    if vis_evidence:
        recommendations.append("Examine official seal and signature under high magnification")

    return {
        "summary": {
            "severity": overall_severity,
            "total_findings": total_findings,
            "high": high_count,
            "medium": med_count,
            "low": low_count,
            "checks_completed": checks_completed,
            "checks_total": checks_total,
        },
        "categories": categories_dict,
        "hypotheses": hypotheses,
        "origin_indicators": origin_indicators,
        "recommendations": recommendations,
    }

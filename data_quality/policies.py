"""Versioned suitability rules, not clinical cutoffs or wellness score formulas."""
VERSION = 'vitalis-personal-quality-1.0.0'
USE = 'source-separated nonclinical descriptive inspection; no pooled totals or clinical decisions'
POLICIES = {
 'hrv_sdnn': {'type':'HKQuantityTypeIdentifierHeartRateVariabilitySDNN','units':['ms'],'review_range':[1,300],'duration_review_seconds':300,'context':'Underlying RR protocol/window is not verified by an export sample interval.'},
 'hrv_rmssd': {'type':'HKQuantityTypeIdentifierHeartRateVariabilityRMSSD','units':['ms'],'review_range':[1,300],'duration_review_seconds':300,'context':'Explicit RMSSD declaration required; never substitute SDNN. Custom identifiers require protocol review.'},
 'heart_rate': {'type':'HKQuantityTypeIdentifierHeartRate','units':['count/min','bpm'],'review_range':[20,250],'duration_review_seconds':300,'context':'Activity/rest context may be absent; no diagnosis from unusual rates.'},
 'resting_heart_rate': {'type':'HKQuantityTypeIdentifierRestingHeartRate','units':['count/min','bpm'],'review_range':[20,160],'duration_review_seconds':86400,'context':'Provider-derived resting rate; not interchangeable with an arbitrary heart-rate sample.'},
 'sleep': {'type':'HKCategoryTypeIdentifierSleepAnalysis','units':[],'duration_review_seconds':86400,'use':'source-separated recorded asleep-interval inspection; not total sleep or complete stage architecture','context':'In-bed/awake remain valid original categories but are excluded from this asleep-specific use. Coarse/detailed stages cannot be summed blindly.'},
 'steps': {'type':'HKQuantityTypeIdentifierStepCount','units':['count'],'duration_review_seconds':93600,'context':'Recorded increments only; no automatic cross-source sum or daily allocation.'},
 'active_energy': {'type':'HKQuantityTypeIdentifierActiveEnergyBurned','units':['kcal','kJ'],'duration_review_seconds':93600,'context':'Units stay separate; no conversion, pooled total or comparison without context.'},
 'respiratory_rate': {'type':'HKQuantityTypeIdentifierRespiratoryRate','units':['count/min','breaths/min'],'review_range':[4,60],'duration_review_seconds':3600,'context':'Measurement/activity/sleep protocol may be unknown.'},
 'vo2_max': {'type':'HKQuantityTypeIdentifierVO2Max','units':['mL/min·kg','ml/min·kg','mL/kg/min','ml/kg/min'],'review_range':[5,100],'duration_review_seconds':86400,'context':'Provider fitness estimate, not a laboratory assessment. Daily cadence is not assumed.'},
}
SLEEP = {
 'HKCategoryValueSleepAnalysisInBed':'in_bed', 'HKCategoryValueSleepAnalysisAwake':'awake',
 'HKCategoryValueSleepAnalysisAsleep':'asleep_unspecified','HKCategoryValueSleepAnalysisAsleepUnspecified':'asleep_unspecified',
 'HKCategoryValueSleepAnalysisAsleepCore':'core','HKCategoryValueSleepAnalysisAsleepDeep':'deep','HKCategoryValueSleepAnalysisAsleepREM':'rem',
 '0':'in_bed','1':'asleep_unspecified','2':'awake','3':'core','4':'deep','5':'rem',
}
REFERENCES = [
 'https://developer.apple.com/documentation/healthkit/hkquantitytypeidentifier/heartratevariabilitysdnn',
 'https://developer.apple.com/documentation/healthkit/hkcategoryvaluesleepanalysis',
 'https://developer.apple.com/documentation/healthkit/hkquantitytypeidentifier/vo2max',
]

def metric_for(original_type):
    for metric,policy in POLICIES.items():
        if original_type==policy['type']:return metric
    lowered=original_type.casefold()
    if 'sdnn' in lowered and 'rmssd' in lowered:return 'ambiguous_hrv'
    if 'rmssd' in lowered:return 'hrv_rmssd'
    return None

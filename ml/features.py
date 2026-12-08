FEATURE_COLUMNS = [
    "device_id",
    "window_start",
    "msg_count",
    "msg_rate",
    "value_mean",
    "value_std",
    "value_min",
    "value_max",
    "value_delta_max",
    "interval_mean",
    "interval_std",
    "cmd_count",
    "unique_clients",
    "failed_cmd_count",
]

def extract_features(df):
    """
    veri tablosundan model için gerekli sütunları seçer
    """
    return df[FEATURE_COLUMNS].copy()
MODEL_FEATURE_COLUMNS = [
    "msg_count",
    "msg_rate",
    "value_mean",
    "value_std",
    "value_min",
    "value_max",
    "value_delta_max",
    "interval_mean",
    "interval_std",
    "cmd_count",
    "unique_clients",
    "failed_cmd_count",
]


def prepare_model_features(df):
    """
    Modelin kullanacağı sayısal sütunları seçer.
    """
    return df[MODEL_FEATURE_COLUMNS].copy()
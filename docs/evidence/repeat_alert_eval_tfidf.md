# Repeat & Alert Evaluation (tfidf)

- **Caveat:** Synthetic data evaluation. Ground-truth is_planted_repeat reflects generator chain planting, whereas code is_repeat measures any prior cluster closure within REPEAT_WINDOW_DAYS.
- **Repeat overall:** `{"tp": 1022, "fp": 4579, "fn": 486, "precision": 0.1825, "recall": 0.6777}`
- **Spike eval:** `{"p8_primary_cluster": 381, "p8_spike_recall": 1.0, "time_to_identify_days": 8.25, "non_p8_spike_false_alarms": 4}`
- **Alerts by pattern:** `{"CLUSTER_P3": {"spike": 0, "repeat_surge": 2, "fast_close_return": 0}, "CLUSTER_P4": {"spike": 0, "repeat_surge": 2, "fast_close_return": 0}, "CLUSTER_P5": {"spike": 0, "repeat_surge": 2, "fast_close_return": 0}, "CLUSTER_P7": {"spike": 0, "repeat_surge": 2, "fast_close_return": 13}, "CLUSTER_P8": {"spike": 6, "repeat_surge": 0, "fast_close_return": 0}, "background": {"spike": 4, "repeat_surge": 53, "fast_close_return": 0}}`

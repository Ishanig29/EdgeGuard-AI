from ml.data import CLASSES, N_FEATURES, make_dataset, sample_event


def test_dataset_shapes_and_labels():
    X, y = make_dataset(200, seed=1)
    assert X.shape == (200, N_FEATURES)
    assert set(y.tolist()) <= set(range(len(CLASSES)))


def test_sample_event_is_simulated_and_valid():
    feats, label = sample_event()
    assert len(feats) == N_FEATURES
    assert label in CLASSES

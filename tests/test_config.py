import Config as config


class TestConfigConstants:
    def test_default_categories(self):
        assert len(config.DEFAULT_CATEGORIES) >= 5
        assert "Alimentação" in config.DEFAULT_CATEGORIES
        assert "Transporte" in config.DEFAULT_CATEGORIES

    def test_token_exists(self):
        assert isinstance(config.TOKEN, str)

    def test_database_default(self):
        assert config.DATABASE is not None

    def test_max_date_interval_default(self):
        assert config.MAX_DATE_INTERVAL > 0

    def test_local_mode_default(self):
        assert isinstance(config.local_mode, bool)

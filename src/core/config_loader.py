import yaml
import os
from typing import Dict, Any

class ConfigLoader:
    def __init__(self, config_path: str = "config/config.yaml", rules_path: str = "config/rules.yaml"):
        self.config_path = config_path
        self.rules_path = rules_path
        self.config = self._load_yaml(config_path)
        self.rules = self._load_yaml(rules_path)

    def _load_yaml(self, path: str) -> Dict[str, Any]:
        if not os.path.exists(path):
            return {}
        with open(path, 'r') as f:
            return yaml.safe_load(f)

    def reload(self):
        self.config = self._load_yaml(self.config_path)
        self.rules = self._load_yaml(self.rules_path)

    def get_system_config(self) -> Dict[str, Any]:
        return self.config.get('system', {})

    def get_processing_config(self) -> Dict[str, Any]:
        return self.config.get('processing', {})

    def get_dashboard_config(self) -> Dict[str, Any]:
        return self.config.get('dashboard', {})

    def get_alerting_config(self) -> Dict[str, Any]:
        return self.config.get('alerting', {})

    def get_rules(self) -> list:
        return self.rules.get('rules', [])

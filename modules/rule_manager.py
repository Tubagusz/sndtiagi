"""
Rule Manager Module
Handles loading, saving, and access to configurable rules for KML parsing and DWG generation.
"""
import json
import os
import io

class RuleManager:
    """Manages rules.json configuration."""
    
    DEFAULT_RULES_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'rules.json')
    
    def __init__(self, rules_path=None):
        self.rules_path = rules_path or self.DEFAULT_RULES_PATH
        self.rules = self.load_rules()
        
    def load_rules(self):
        """Load rules from JSON file, or return defaults if not found."""
        if not os.path.exists(self.rules_path):
            return self._get_default_rules()
        
        try:
            with open(self.rules_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading rules.json: {e}")
            return self._get_default_rules()
            
    def save_rules(self, new_rules):
        """Save new rules to JSON file."""
        try:
            # Basic validation
            if not isinstance(new_rules, dict):
                raise ValueError("Rules must be a dictionary")
                
            with open(self.rules_path, 'w', encoding='utf-8') as f:
                json.dump(new_rules, f, indent=4)
            
            self.rules = new_rules
            return True, "Rules saved successfully"
        except Exception as e:
            return False, str(e)
            
    def get_keywords(self):
        """Get recognition patterns."""
        return self.rules.get('recognition_patterns', {})
        
    def get_layer_config(self):
        """Get layer configuration."""
        return self.rules.get('layers', {})
        
    def get_block_mapping(self):
        """Get block mapping."""
        return self.rules.get('block_mapping', {})

    def _get_default_rules(self):
        """Fallback rules if file is missing."""
        return {
            "recognition_patterns": {
                "tiang": ["tiang", "pole", "tg", "p-"],
                "odp": ["odp", "optical distribution point", "fd", "fat"],
                "odc": ["odc", "optical distribution cabinet"],
                "olt": ["olt", "optical line terminal"],
                "closure": ["closure", "joint", "sambungan", "splice"],
                "otp": ["otp", "ont", "onu", "roset"],
                "kabel_feeder": ["kabel", "cable", "feeder"],
                "kabel_distribusi": ["distribusi", "dist", "drop"]
            },
            "layers": {
                "TIANG": {"color": 4, "linetype": "Continuous"},
                "ODP": {"color": 3, "linetype": "Continuous"},
                "ODC": {"color": 2, "linetype": "Continuous"},
                "OLT": {"color": 6, "linetype": "Continuous"},
                "HOMEPASS_POINT": {"color": 6, "linetype": "Continuous"},
                "LABEL": {"color": 7, "linetype": "Continuous"},
                "TITLE_BLOCK": {"color": 7, "linetype": "Continuous"}
            },
            "block_mapping": {
                "tiang": "TIANG",
                "odp": "ODP",
                "odc": "ODC",
                "olt": "OLT",
                "closure": "CLOSURE",
                "otp": "OTP",
                "homepass": "HOMEPASS"
            }
        }

import json
import os
import shutil
from modules.rule_manager import RuleManager

class TemplateManager:
    """Manages rule templates (save, load, list)."""
    
    TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'templates', 'rules')
    
    def __init__(self):
        os.makedirs(self.TEMPLATE_DIR, exist_ok=True)
        self.rule_manager = RuleManager()

    def get_templates(self):
        """List all available templates."""
        templates = []
        
        # Built-in templates (hardcoded for now, or could be files)
        defaults = [
            {"name": "Telkom Standard", "id": "telkom_std", "type": "system"},
            {"name": "MyRepublik Standard", "id": "myrepublik_std", "type": "system"}
        ]
        templates.extend(defaults)
        
        # User saved templates
        if os.path.exists(self.TEMPLATE_DIR):
            for f in os.listdir(self.TEMPLATE_DIR):
                if f.endswith('.json'):
                    templates.append({
                        "name": f.replace('.json', ''), 
                        "id": f, 
                        "type": "user"
                    })
        
        return templates

    def save_template(self, name, rules):
        """Save current rules as a template."""
        if not name:
            return False, "Template name is required"
            
        filename = f"{name}.json"
        filepath = os.path.join(self.TEMPLATE_DIR, filename)
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(rules, f, indent=4)
            return True, "Template saved successfully"
        except Exception as e:
            return False, str(e)

    def load_template(self, template_id):
        """Load a template by ID."""
        # Check system templates
        if template_id == 'telkom_std':
            return self._get_default_rules() # Fallback to default for now
        elif template_id == 'myrepublik_std':
            # Slightly modified rules for MyRepublik example
            rules = self._get_default_rules()
            rules['layers']['TIANG']['color'] = 1 # Red for MyRepublik poles?
            return rules
            
        # Check user templates
        filepath = os.path.join(self.TEMPLATE_DIR, template_id)
        if os.path.exists(filepath):
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading template: {e}")
                return self._get_default_rules()
        
        return self._get_default_rules()

    def delete_template(self, template_id):
        """Delete a user template."""
        filepath = os.path.join(self.TEMPLATE_DIR, template_id)
        if os.path.exists(filepath):
            try:
                os.remove(filepath)
                return True, "Template deleted"
            except Exception as e:
                return False, str(e)
        return False, "Template not found"

    def _get_default_rules(self):
        """Helper to get default rules from RuleManager."""
        return self.rule_manager._get_default_rules()

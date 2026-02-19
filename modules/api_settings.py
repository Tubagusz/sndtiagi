
import os
from dotenv import set_key, load_dotenv

ENV_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env')

def update_env_variable(key, value):
    try:
        if not os.path.exists(ENV_PATH):
            with open(ENV_PATH, 'w') as f:
                f.write('')
        
        # set_key updates the .env file
        success, key_to_set, value_to_set = set_key(ENV_PATH, key, value, quote_mode='always')
        
        # Reload env for the current process
        os.environ[key] = value
        
        return True, f"Updated {key}"
    except Exception as e:
        return False, str(e)

def get_env_variable(key, default=''):
    return os.environ.get(key, default)

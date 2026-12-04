# Hello world: the smallest function the platform deploys. Standard library only, so it fits inline in the stack.
import json, os

def run(event, context):
    name = 'world'
    if isinstance(event, dict) and isinstance(event.get('name'), str):
        name = event['name'][:64]
    return {
        'message': f'hello {name}!',
        'function': os.environ.get('AWS_LAMBDA_FUNCTION_NAME', 'local'),
        'version': os.environ.get('SWS_VERSION', 'local'),
        'region': os.environ.get('AWS_REGION', 'local'),
    }

if __name__ == '__main__':
    print(json.dumps(run({'name': 'local'}, None)))

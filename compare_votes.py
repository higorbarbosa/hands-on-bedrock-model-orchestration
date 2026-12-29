"""Optional CloudShell exercise. One paid Bedrock request per model and case."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from lambda_function import lambda_handler

ROOT = Path(__file__).resolve().parent


def main():
    import boto3
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cases', nargs='+', choices=[f'{n:02}' for n in range(1, 8)])
    cases = parser.parse_args().cases
    workflow = json.loads((ROOT / 'workflow.json').read_text())
    branches = workflow['States']['Three votes']['Branches']
    client = boto3.client('bedrock-runtime', region_name='us-east-1')

    def invoke(branch, message):
        params = branch['States'][branch['StartAt']]['Parameters']
        body = dict(params['Body'], messages=[{'role': 'user', 'content': [{'text': message}]}])
        result = client.invoke_model(modelId=params['ModelId'], body=json.dumps(body),
                                     contentType='application/json', accept='application/json')
        return {'Body': json.load(result['body'])}

    with ThreadPoolExecutor(max_workers=3) as pool:
        for case in cases:
            event = json.loads((ROOT / 'inputs' / 'votes' / (case + '.json')).read_text())
            jobs = [pool.submit(invoke, branch, event['message']) for branch in branches]
            event['results'] = [job.result() for job in jobs]
            result = lambda_handler(event, None)
            print(case, event['message'])
            for branch, vote in zip(branches, result['votes']):
                print(f"  {branch['StartAt']:<8} {vote}")
            print("  Queue  ", result['queue'])


if __name__ == '__main__':
    main()

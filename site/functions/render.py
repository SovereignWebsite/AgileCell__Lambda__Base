#!/usr/bin/env python3
"""Render function/function.json and its source into a CloudFormation template (JSON), one stack per function per region.
Usage (from the repository root): python3 site/functions/render.py site/functions/hello-world > site/functions/hello-world/template.json
The stack makes: the function, its own execution role (inside a permissions boundary the page passes in), its log group.
Nothing else. Deleting the stack removes all three. No function URL: the page calls Invoke, signed."""
import json, sys, pathlib

INLINE_LIMIT = 4096  # characters of inline code we allow; to confirm against AWS's CloudFormation documentation
ROLE_NAME_LIMIT = 64  # IAM role name limit; to confirm against AWS's IAM documentation (cl-8.aws.iam review point 10)
LONGEST_REGION = 'ap-southeast-2'  # a long region name, for the worst case (role names end -<stage>-<region>)

def render(folder='site/functions/hello-world'):
    folder = pathlib.Path(folder)
    spec = json.loads((folder / 'function.json').read_text())
    code = (folder / spec['source']).read_text()
    if len(code) > INLINE_LIMIT:
        raise SystemExit(f"{spec['source']} is {len(code)} characters; inline code is capped at {INLINE_LIMIT}")
    longest = f"sws-fn-{spec['name']}-prod-{LONGEST_REGION}"
    if len(longest) > ROLE_NAME_LIMIT:
        raise SystemExit(f"role name {longest} is {len(longest)} characters; IAM role names are capped at {ROLE_NAME_LIMIT}: shorten the function name")
    if spec['aws_actions']:
        raise SystemExit('aws_actions beyond the function\'s own logs need a reviewed boundary first (plan 1, section 4)')
    fn = {'Fn::Sub': 'sws-fn-' + spec['name'] + '-${Stage}'}
    log_group = {'Fn::Sub': '/aws/lambda/sws-fn-' + spec['name'] + '-${Stage}'}
    tags = dict(spec.get('tags', {}))
    tags.update({'sws:function': spec['name'], 'sws:cell': spec['cell'], 'sws:version': spec['version']})
    tag_list = [{'Key': k, 'Value': v} for k, v in sorted(tags.items())] + [
        {'Key': 'sws:stage', 'Value': {'Ref': 'Stage'}},
        {'Key': 'sws:commit', 'Value': {'Ref': 'Commit'}},
        {'Key': 'sws:plan', 'Value': {'Ref': 'PlanId'}},
    ]
    return {
        'AWSTemplateFormatVersion': '2010-09-09',
        'Description': f"sws-fn-{spec['name']} {spec['version']} ({spec['cell']}): {spec['description']}",
        'Parameters': {
            'Stage': {'Type': 'String', 'Default': 'dev', 'AllowedPattern': '^(dev|qa|prod)$'},
            'PermissionsBoundaryArn': {'Type': 'String', 'AllowedPattern': '^arn:aws:iam::[0-9]{12}:policy/sws-aws-platform-boundary-fn$',
                                       'Description': 'The boundary every function role carries (plan 1, section 4)'},
            'Commit': {'Type': 'String', 'AllowedPattern': '^[0-9a-f]{7,40}$', 'Description': 'The cell commit this template was rendered from'},
            'PlanId': {'Type': 'String', 'AllowedPattern': '^[A-Za-z0-9._:-]{1,128}$', 'Description': 'The plan the owner approved'},
            'ReservedConcurrency': {'Type': 'Number', 'Default': 0, 'MinValue': 0, 'MaxValue': 10,
                                    'Description': '0 leaves it unset (a reservation can fail on accounts with a low concurrency limit)'},
        },
        'Conditions': {'CapConcurrency': {'Fn::Not': [{'Fn::Equals': [{'Ref': 'ReservedConcurrency'}, 0]}]}},
        'Resources': {
            'LogGroup': {
                'Type': 'AWS::Logs::LogGroup',
                'DeletionPolicy': 'Delete',
                'Properties': {'LogGroupName': log_group, 'RetentionInDays': spec['log_retention_days'], 'Tags': tag_list},
            },
            'Role': {
                'Type': 'AWS::IAM::Role',
                'Properties': {
                    'RoleName': {'Fn::Sub': 'sws-fn-' + spec['name'] + '-${Stage}-${AWS::Region}'},
                    'Description': f"Execution role of sws-fn-{spec['name']}: its own logs only",
                    'PermissionsBoundary': {'Ref': 'PermissionsBoundaryArn'},
                    'AssumeRolePolicyDocument': {'Version': '2012-10-17', 'Statement': [{
                        'Effect': 'Allow', 'Principal': {'Service': 'lambda.amazonaws.com'}, 'Action': 'sts:AssumeRole',
                        'Condition': {'StringEquals': {'aws:SourceAccount': {'Ref': 'AWS::AccountId'}}}}]},
                    'Policies': [{'PolicyName': 'own-logs', 'PolicyDocument': {'Version': '2012-10-17', 'Statement': [{
                        'Sid': 'OwnLogGroupOnly', 'Effect': 'Allow', 'Action': ['logs:CreateLogStream', 'logs:PutLogEvents'],
                        'Resource': {'Fn::Sub': '${LogGroup.Arn}'}}]}}],
                    'Tags': tag_list,
                },
            },
            'Function': {
                'Type': 'AWS::Lambda::Function',
                'Properties': {
                    'FunctionName': fn,
                    'Description': spec['description'][:256],
                    'Runtime': spec['runtime'],
                    'Architectures': [spec['architecture']],
                    'Handler': spec['handler'],
                    'MemorySize': spec['memory_mb'],
                    'Timeout': spec['timeout_s'],
                    'Role': {'Fn::GetAtt': ['Role', 'Arn']},
                    'Code': {'ZipFile': code},
                    'Environment': {'Variables': {'SWS_VERSION': spec['version']}},
                    'LoggingConfig': {'LogGroup': {'Ref': 'LogGroup'}},
                    'ReservedConcurrentExecutions': {'Fn::If': ['CapConcurrency', {'Ref': 'ReservedConcurrency'}, {'Ref': 'AWS::NoValue'}]},
                    'Tags': tag_list,
                },
            },
        },
        'Outputs': {
            'FunctionArn': {'Value': {'Fn::GetAtt': ['Function', 'Arn']}},
            'RoleArn': {'Value': {'Fn::GetAtt': ['Role', 'Arn']}},
            'LogGroupName': {'Value': {'Ref': 'LogGroup'}},
        },
    }

if __name__ == '__main__':
    print(json.dumps(render(*sys.argv[1:2]), indent=2))

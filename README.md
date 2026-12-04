# AgileCell__Lambda__Base
base.lambda.cells.sovereignweb.site: The template for every Lambda function on the platform: hello world first, tagged, least privilege, created and deleted from aws.platform.sovereignweb.site in any region.

## What is here

- `site/functions/hello-world/function.json`: the function's spec (name, runtime, architecture, memory, timeout, the AWS actions it needs: none).
- `site/functions/hello-world/handler.py`: the code, standard library only, so it goes inline in the stack.
- `site/functions/render.py`: turns a spec into a CloudFormation template; `site/functions/hello-world/template.json` is its output.
- `site/functions/test_functions.py`: the handler, and the template's rules: three resources only (function, role, log group), no function URL, a role that trusts Lambda in this account only, carries the boundary and may write only its own log group, every resource tagged.

Run, from the repository root:

```
python3 -m unittest discover -s site/functions -p 'test_*.py'
python3 site/functions/render.py site/functions/hello-world > site/functions/hello-world/template.json
cfn-lint site/functions/hello-world/template.json
```

The stack is created and deleted from aws.platform.sovereignweb.site as a plan the owner approves. Nothing here touches AWS.

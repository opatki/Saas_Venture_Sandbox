Before you go on (not on camera)
Open two terminal tabs, both in week6/day3-aws-infra. In each, run A=scripts/aws-local.sh.
Run docker ps --filter name=floci. It should show healthy.
Run $A cloudformation list-stacks. It should show no live day3-app. If you rehearse, delete the stack afterwards with $A cloudformation delete-stack --stack-name day3-app.
Open these in your editor:
infrastructure/application.yaml, scrolled to the Service resource.
parameters.used.json.
update-parameters.json.
Increase the terminal font size.

PART 1: The problem (0:00–0:35)
[SAY, with the editor or a blank screen showing]
The deliverable was to write the infrastructure: the network, the load balancer, the security rules, the permissions and the storage for the app they gave us in the started code. Essentially, it was to make it so that anyone can rebuild it with one command. The tool for that is CloudFormation. You describe what you want in a YAML file, and AWS builds it, in order, and can also tear it down cleanly.
Since we didn’t want any cloud bills, we used Floci, which is a local AWS emulator in Docker."
PART 2: The approach (0:35–1:30)
[DO: switch to application.yaml, scroll slowly past the resource list]
[SAY]
"The template builds 26 resources. There's the VPC, a private network. Inside it, a load balancer. Behind it, one container runs the app, and a bucket sits to the side for storage.
2 design decisions mattered most."
[DO: scroll to the security groups, then the Service block with AssignPublicIp: DISABLED]
[SAY]
Highlight line 151, ctrl f assignpublicIp
"The first design decision was least access. I made sure to only accept traffic on port 18080, only from my IP range and it has no public IP. Nobody can walk around the load balancer.
Highlight line 210
Second one was no accidental permissions. The app's IAM roles can start a container and nothing else. The bucket blocks all public access.

[DO: flip to parameters.used.json]
[SAY]
"The template takes six parameters, and bad values get rejected before anything is created. I wrote a validator with 12 unit tests, and I wrote the tests first.
PART 3: Live demo (1:30–2:50)
[DO: tab 1. Type and run]
$A cloudformation create-stack --stack-name day3-app \
  --template-body file://infrastructure/application.yaml \
  --parameters file://parameters.used.json --capabilities CAPABILITY_IAM
[SAY while it runs]
"One command. CloudFormation works out the order itself: network first, then the load balancer, then the container."
[DO]
$A cloudformation describe-stacks --stack-name day3-app --query 'Stacks[0].StackStatus' --output text
[SAY]
"CREATE_COMPLETE. All 26 resources are up."
[DO]
URL=$($A cloudformation describe-stacks --stack-name day3-app \
  --query 'Stacks[0].Outputs[?OutputKey==`ApplicationUrl`].OutputValue | [0]' --output text)
curl -i "$URL/health"; curl "$URL/status"
[SAY]
"That URL came from the stack's outputs, not from me typing it. /health returns 200, and /status says the deployment label is initial."
[DO: ask the audience, with a pause]
"Now, to preview the change I’ll type in this command"
[DO]
$A cloudformation create-change-set --stack-name day3-app --change-set-name label-day3-v2 \
  --change-set-type UPDATE --use-previous-template \
  --parameters file://update-parameters.json --capabilities CAPABILITY_IAM
$A cloudformation describe-change-set --stack-name day3-app --change-set-name label-day3-v2 \
  --query 'Changes[].ResourceChange.[LogicalResourceId,Action,Replacement]' --output text
[SAY, pointing at the output]
"Only two resources change: the task definition (the container's recipe) and the service. No network, no permissions, no bucket. That's the safety net. If this had said 'replace the VPC', I'd stop."
[DO]
$A cloudformation execute-change-set --stack-name day3-app --change-set-name label-day3-v2
[SAY while it runs, about 30 seconds]
"While it rolls out, the point is that the old task keeps serving until the new one is ready."
[DO: when the stack shows UPDATE_COMPLETE]
curl "$URL/status"
[SAY]
"day3-v2. Same URL, new label, and nothing else touched."
Fallback: if the update drags, run the curl anyway and say "the rollout is still draining, I'll show the result from my evidence log." Then open docs/evidence.md section 5.
PART 4: Wrap-up (2:50–3:00)
[SAY]
"Afterwards I deleted the stack and checked every resource ID, so nothing was left behind.
One limitation, stated plainly: the emulator doesn't enforce security-group egress rules, so the locked-down design is proven as template intent, not as enforcement. I marked that as partial in my evidence rather than claiming a pass.
The takeaway is that infrastructure as code means previewable, repeatable and deletable. Questions?"


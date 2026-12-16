> "Hello everyone, for this sprint, I implemented 2 things: our CI/CD pipeline and our OCR engine. I'll cover our CI/CD pipeline first. Then I'll show the OCR receipt flow, which turns an uploaded receipt into structured data using S3, SQS, Lambda and Textract."


[Diagram in ci-cd.md`]
> Here’s an overview of our pipeline. 
> A push to `dev` starts two jobs, one after the other."


*Point to the first rectangle.*
> "The build job builds an arm64 image, scans it with Trivy, pushes it to ECR tagged with the git SHA, then signs the image digest with cosign."


*Point to the second rectangle.*
> "When the build passes, the deploy job starts on its own. It verifies the signature, builds the frontend, updates the CloudFormation stack using our `mjolnir.sh` script, and waits until the ECS service is stable to deploy."


**SAY (the approval step):**
> "We originally planned a manual approval step between the build and deploy steps, but we dropped it since we needed required reviewers in Github and that isn't available for private repos on the free plan. 
> So, we decided that the PR review and branch protection on `dev` would be enough protection to build and deploy directly.


*Point to the two subgraph labels.*
> "Notice that there are two different roles: BuildRole and DeployRole. We designed this so that the build job can push and sign images but can't touch the stack, and the deploy job can update the stack but only accepts an image that was signed by this workflow on the `dev` branch.


[Show run on github]
> "This is the real run that built and deployed the app this morning. Build finished, and deploy started straight away. 
> Neither job has an AWS key. Each one asks GitHub for a short-lived token and trades it for temporary credentials."


[Show BuildRole's IAM Console]
> "In the IAM console, we can see the trust relationships for the 2 roles. BuildRole only trusts a push to `dev` 
[Highlight token actions]
> (we can change this to main before we merge obviously). BuildRole can push to one ECR repository and nothing else.
[Show DeployRole's IAM Console]
> DeployRole only trusts jobs in the `prod` environment. 
[Highlight token actions]
> Also, DeployRole has no IAM write access.


> So, each role trusts exactly one token subject. We built it this way so a leaked token or a bad workflow change can only do the one job that role exists for, instead of giving the whole pipeline access to everything. So, if the pipeline is compromised, there isn't much damage."


[Show ECR Console]


> In the ECR console, we can see the image, tagged by SHA, and next to it the cosign signature. 
> Fargate doesn't check signatures itself, so the deploy job's verify step is the enforcement so that only an image built by this workflow on `dev` can be deployed."


[Show Diagram README.md]
> "Now I'll cover the OCR. When the backend uploads a receipt to S3, and then sends a notification to an SQS queue. 
> The Lambda reads the queue and runs Textract. It saves the result to DynamoDB and publishes a `ReceiptOcrComplete` event to Kafka, which the backend consumes. Messages that fail five times go to a dead-letter queue. 
> This is all provisioned with SAM and nested in the main CloudFormation stack, so one deploy creates it."


> Now I’ll quickly demo a receipt upload."
> "I'm uploading a real receipt photo here from Staples


[Receipts page, click **Upload Receipt** and upload `staples.jpg`.]
> "While that runs: the file lands in S3, S3 queues a message, and the Lambda picks it up and sends the image to Textract. 
> We can see that it is 125 dollars. The result is saved, and an event goes back to the backend. The page updates by itself because the backend pushes the status over server-sent events, so there's no refresh."


[S3 console]
> "This is the S3 console. Now if we refresh, we see that it created a new folder 
[click on the folder]
> with the new uploaded receipt"


[DynamoDB console]
> "And in the DynamoDB console. Here's the result it saved. We can see that the price is 125 and the merchant is Staples which is what we saw in the app as well"


[staples.json]
> I’ll quickly show you the textract output and how it reads the receipts. The raw Textract response is dropped after parsing but this is what Textract sends back for this particular receipt: a list of fields, each with a type, a value and a confidence."


[ReceiptOcrProcessor.java:112-118]
> "There’s one important thing with Textract I wanted to highlight. How do we prevent already processed uploads from getting run through the engine twice?
> At line 112, it checks for an existing result. If the upload is already processed, it skips Textract, so we don't pay for it twice, and just republishes the initial result. 


[lines `140-146`]
> At line 140 it stores the result before publishing. If Kafka is down, the result is already saved, and the retry replays the publish. The DynamoDB write is also conditional, so an old upload can never overwrite a re-upload's result."


[Show Cloudwatch alarms]
> "We also monitor all of this with CloudWatch alarms covering the Lambda, the queue, the dead-letter queue and cost per receipt. Together these two pieces get code to production with no stored secrets, and turn a phone photo into matched data in seconds. Aarush can talk more about these so i'll hand it off to him"



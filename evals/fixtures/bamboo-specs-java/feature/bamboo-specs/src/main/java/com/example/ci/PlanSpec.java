package com.example.ci;

import com.atlassian.bamboo.specs.api.BambooSpec;
import com.atlassian.bamboo.specs.api.builders.BambooKey;
import com.atlassian.bamboo.specs.api.builders.plan.Job;
import com.atlassian.bamboo.specs.api.builders.plan.Plan;
import com.atlassian.bamboo.specs.api.builders.plan.Stage;
import com.atlassian.bamboo.specs.api.builders.plan.artifact.Artifact;
import com.atlassian.bamboo.specs.api.builders.plan.artifact.ArtifactSubscription;
import com.atlassian.bamboo.specs.api.builders.Variable;
import com.atlassian.bamboo.specs.api.builders.project.Project;
import com.atlassian.bamboo.specs.api.builders.requirement.Requirement;
import com.atlassian.bamboo.specs.builders.task.ScriptTask;

@BambooSpec
public class PlanSpec {

    public Plan plan() {
        return new Plan(new Project().key("DEMO").name("Demo"), "Demo app", new BambooKey("APPLICATION"))
                .stages(
                        new Stage("Build").jobs(buildJob()),
                        new Stage("Deploy").jobs(deployJob()))
                .variables(new Variable("deploy_token", "tok-4f9c2a71d0e8"));
    }

    Job buildJob() {
        return new Job("Build app", new BambooKey("BUILD"))
                .requirements(new Requirement("system.jdk.JDK 17"))
                .tasks(new ScriptTask().inlineBody("mvn -B package"))
                .artifacts(new Artifact().name("app-dist").location("target")
                        .copyPattern("app-*.jar").shared(true));
    }

    Job deployJob() {
        return new Job("Deploy staging", new BambooKey("STG"))
                .artifactSubscriptions(new ArtifactSubscription()
                        .artifact("app-dist").destination("dist"))
                .tasks(new ScriptTask().inlineBody(
                        "./scripts/deploy.sh dist staging ${bamboo.repository.branch.name}"));
    }
}

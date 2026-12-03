package com.example.ci;

import com.atlassian.bamboo.specs.api.BambooSpec;
import com.atlassian.bamboo.specs.api.builders.BambooKey;
import com.atlassian.bamboo.specs.api.builders.plan.Job;
import com.atlassian.bamboo.specs.api.builders.plan.Plan;
import com.atlassian.bamboo.specs.api.builders.plan.PlanIdentifier;
import com.atlassian.bamboo.specs.api.builders.plan.Stage;
import com.atlassian.bamboo.specs.api.builders.plan.artifact.Artifact;
import com.atlassian.bamboo.specs.api.builders.plan.artifact.ArtifactSubscription;
import com.atlassian.bamboo.specs.api.builders.plan.dependencies.Dependencies;
import com.atlassian.bamboo.specs.api.builders.project.Project;
import com.atlassian.bamboo.specs.api.builders.requirement.Requirement;
import com.atlassian.bamboo.specs.builders.task.ScriptTask;

@BambooSpec
public class PlanSpec {

    public Plan plan() {
        return new Plan(new Project().key("DEMO").name("Demo"), "Demo app", new BambooKey("APP"))
                .stages(
                        new Stage("Build").jobs(buildJob()),
                        new Stage("Deploy").jobs(deployJob()),
                        new Stage("Verify").jobs(smokeJob(), integrationJob()))
                .dependencies(new Dependencies()
                        .childPlans(new PlanIdentifier("DEMO", "SMOKE")));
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
                .requirements(new Requirement("system.jdk.JDK 17"))
                .artifactSubscriptions(new ArtifactSubscription()
                        .artifact("app-dist").destination("dist"))
                .tasks(new ScriptTask().inlineBody("./scripts/deploy.sh dist staging"));
    }

    Job smokeJob() {
        return new Job("Smoke staging", new BambooKey("SMK"))
                .requirements(new Requirement("system.jdk.JDK 17"))
                .artifactSubscriptions(new ArtifactSubscription()
                        .artifact("app-dist").destination("dist"))
                .tasks(new ScriptTask().inlineBody("./scripts/smoke.sh dist staging"));
    }

    Job integrationJob() {
        return new Job("Integration staging", new BambooKey("INT"))
                .requirements(new Requirement("system.jdk.JDK 17"))
                .artifactSubscriptions(new ArtifactSubscription()
                        .artifact("app-dist").destination("dist"))
                .tasks(new ScriptTask().inlineBody("./scripts/integration.sh dist staging"));
    }
}

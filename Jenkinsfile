pipeline {
  agent any
  parameters {
    string(name: 'SMOKE_BASE_URL', defaultValue: 'http://host.docker.internal:18080',
      description: 'Ingress URL reachable from the Jenkins container')
  }
  options {
    timestamps()
    skipDefaultCheckout(true)
    disableConcurrentBuilds()
    buildDiscarder(logRotator(numToKeepStr: '20'))
  }
  triggers {
    pollSCM('H/2 * * * *')
    cron('H 2 * * *')
  }
  environment {
    // The host Docker daemon pushes through the published localhost registry.
    PUSH_REG = 'localhost:5001'
    // k3d nodes resolve the same registry through this Docker network alias.
    CLUSTER_REG = 'k3d-idea-registry:5001'
    NS = 'idea-validator'
  }
  stages {
    stage('Checkout') {
      steps {
        checkout scm
        script {
          env.TAG = sh(returnStdout: true, script: 'git rev-parse --short=7 HEAD').trim()
        }
      }
    }
    stage('Build') {
      when { not { triggeredBy 'TimerTrigger' } }
      steps { sh 'bash scripts/build_all.sh "$TAG"' }
    }
    stage('Push') {
      when { not { triggeredBy 'TimerTrigger' } }
      steps { sh 'bash scripts/push_images.sh "$TAG"' }
    }
    stage('Deploy') {
      when { not { triggeredBy 'TimerTrigger' } }
      steps {
        withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
          sh 'bash scripts/deploy.sh "$TAG"'
        }
      }
    }
    stage('Smoke') {
      when { not { triggeredBy 'TimerTrigger' } }
      steps {
        withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
          sh 'bash scripts/smoke_test.sh'
          sh 'bash scripts/mark_release.sh "$TAG"'
        }
      }
    }
    stage('Nightly Evaluation') {
      when { triggeredBy 'TimerTrigger' }
      steps {
        withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
          sh 'bash scripts/run_eval.sh'
        }
      }
    }
  }
  post {
    success {
      sh 'rm -f "${WORKSPACE}/.release-state/previous-tag"'
    }
    failure {
      script {
        if (fileExists("${env.WORKSPACE}/.release-state/previous-tag")) {
          withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
            sh 'bash scripts/rollback.sh "$TAG" || true'
          }
        }
      }
      echo 'Pipeline failed; deployment rollback was attempted when a deployment had started.'
    }
  }
}

pipeline {
  agent any
  options { timestamps(); skipDefaultCheckout(true) }
  triggers {
    pollSCM('H/2 * * * *')
    cron('H H * * *')
  }
  environment {
    SMOKE_BASE_URL = 'http://host.docker.internal:8080'
    REGISTRY = 'k3d-idea-registry:5001'
  }
  stages {
    stage('Checkout') {
      steps {
        checkout scm
        script { env.TAG = sh(returnStdout: true, script: 'git rev-parse --short=7 HEAD').trim() }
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
        }
      }
    }
    stage('Nightly Evaluation') {
      when { triggeredBy 'TimerTrigger' }
      steps {
        withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
          sh '''
            [[ "$(kubectl config current-context)" == "k3d-idea-validator" ]] || {
              echo 'Refusing nightly evaluation outside k3d-idea-validator' >&2
              exit 1
            }
            kubectl delete job verdict-evaluation -n idea-validator --ignore-not-found
            sed "s/:0000000$/:${TAG}/" k8s/base/evaluation-job.yaml | kubectl apply -f -
            kubectl wait --for=condition=complete job/verdict-evaluation -n idea-validator --timeout=30m || {
              kubectl logs job/verdict-evaluation -n idea-validator --all-containers=true || true
              exit 1
            }
          '''
        }
      }
    }
  }
}

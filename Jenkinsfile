pipeline {
  agent any

  options {
    timestamps()
    disableConcurrentBuilds()
    timeout(time: 30, unit: 'MINUTES')
  }

  environment {
    // set to your Docker Hub namespace
    DOCKERHUB_USER = 'anujthorat777'
    APP_NAME       = 'devsecops-api'
    NAMESPACE      = 'devsecops'
    TRIVY_IMAGE    = 'aquasec/trivy:0.58.1'
    HADOLINT_IMAGE = 'hadolint/hadolint:v2.12.0'
  }

  stages {
    stage('Checkout') {
      steps {
        checkout scm
        script {
          def sha = sh(returnStdout: true, script: 'git rev-parse --short=7 HEAD').trim()
          env.IMAGE_TAG = "${env.BUILD_NUMBER}-${sha}"
          env.IMAGE     = "${env.DOCKERHUB_USER}/${env.APP_NAME}:${env.IMAGE_TAG}"
        }
      }
    }

    stage('Lint Dockerfile') {
      steps {
        sh 'docker run --rm -i $HADOLINT_IMAGE < app/Dockerfile'
      }
    }

    stage('Build') {
      steps {
        sh 'docker build -t $IMAGE --build-arg APP_VERSION=$IMAGE_TAG app/'
      }
    }

    stage('Trivy scan') {
      steps {
        // full report for the log, then the gate
        sh '''
          TRIVY="docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v trivy-cache:/root/.cache/ $TRIVY_IMAGE"
          $TRIVY image --no-progress --exit-code 0 $IMAGE
          $TRIVY image --no-progress --exit-code 1 --severity CRITICAL,HIGH --ignore-unfixed $IMAGE
        '''
      }
    }

    stage('Push') {
      steps {
        withCredentials([usernamePassword(credentialsId: 'dockerhub-creds',
                                          usernameVariable: 'HUB_USER',
                                          passwordVariable: 'HUB_TOKEN')]) {
          sh '''
            echo "$HUB_TOKEN" | docker login -u "$HUB_USER" --password-stdin
            docker push $IMAGE
            docker logout
          '''
        }
      }
    }

    stage('Deploy') {
      steps {
        withCredentials([file(credentialsId: 'kind-kubeconfig', variable: 'KUBECONFIG')]) {
          sh '''
            kubectl apply -f k8s/namespace.yaml -f k8s/configmap.yaml \
                          -f k8s/service.yaml -f k8s/ingress.yaml -f k8s/hpa.yaml
            sed "s|IMAGE_PLACEHOLDER|$IMAGE|" k8s/deployment.yaml | kubectl apply -f -

            if ! kubectl -n $NAMESPACE rollout status deploy/$APP_NAME --timeout=120s; then
              kubectl -n $NAMESPACE rollout undo deploy/$APP_NAME
              exit 1
            fi
          '''
        }
      }
    }
  }

  post {
    always {
      sh 'docker image rm $IMAGE || true'
    }
  }
}

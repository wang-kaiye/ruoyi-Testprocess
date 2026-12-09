pipeline {
    agent any

    parameters {
        string(name: 'BRANCH', defaultValue: 'main', description: '要测试的分支')
        string(name: 'PYTEST_ARGS', defaultValue: '', description: '额外的 pytest 参数，例如 -m smoke')
    }

    environment {
        RUOYI_BASE_URL = 'http://127.0.0.1:8080'
        MYSQL_PASSWORD = '123456'
    }

    options {
        timestamps()
        timeout(time: 30, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '20', artifactNumToKeepStr: '10'))
    }

    stages {
        stage('拉取代码') {
            steps {
                git branch: "${params.BRANCH}", url: 'https://gitee.com/y_project/RuoYi-Vue.git'
            }
        }

        stage('构建后端') {
            steps {
                dir('backend') {
                    bat 'mvn -B -DskipTests package'
                }
            }
        }

        stage('启动若依') {
            steps {
                bat '''
                    start /b java -Dfile.encoding=UTF-8 -jar backend\\ruoyi-admin\\target\\ruoyi-admin.jar > backend.log 2>&1
                    powershell -Command "for ($i=0; $i -lt 60; $i++) { try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8080/getInfo' -TimeoutSec 3; if ($r.StatusCode -eq 200) { Write-Host 'backend ready'; break } } catch {}; Start-Sleep -Seconds 3 }"
                '''
            }
        }

        stage('接口自动化') {
            steps {
                dir('autotest') {
                    bat "python -m pytest ${params.PYTEST_ARGS} --alluredir=reports/allure-results --clean-alluredir"
                }
            }
        }
    }

    post {
        always {
            allure includeProperties: false, jdk: '', results: [[path: 'autotest/reports/allure-results']]
            junit allowEmptyResults: true, testResults: 'autotest/reports/*.xml'
            archiveArtifacts artifacts: 'autotest/reports/report.html, backend.log', allowEmptyArchive: true
        }
        failure {
            echo '接口自动化失败：查看 Allure 报告与 backend.log 定位'
        }
    }
}

// Local lab bootstrap. Jenkins reads this once from init.groovy.d on restart.
import hudson.plugins.git.BranchSpec
import hudson.plugins.git.GitSCM
import hudson.security.FullControlOnceLoggedInAuthorizationStrategy
import hudson.security.HudsonPrivateSecurityRealm
import jenkins.install.InstallState
import jenkins.model.Jenkins
import org.jenkinsci.plugins.workflow.cps.CpsScmFlowDefinition
import org.jenkinsci.plugins.workflow.job.WorkflowJob
import com.cloudbees.plugins.credentials.CredentialsScope
import com.cloudbees.plugins.credentials.domains.Domain
import com.cloudbees.plugins.credentials.SystemCredentialsProvider
import org.jenkinsci.plugins.plaincredentials.impl.FileCredentialsImpl
import com.cloudbees.plugins.credentials.SecretBytes

def jenkins = Jenkins.get()
def home = jenkins.rootDir.toPath()
def passwordFile = home.resolve('secrets/initialAdminPassword')
if (!java.nio.file.Files.exists(passwordFile)) {
    throw new IllegalStateException('Jenkins initial password is missing')
}
def password = java.nio.file.Files.readString(passwordFile).trim()
def realm = jenkins.securityRealm instanceof HudsonPrivateSecurityRealm
    ? jenkins.securityRealm : new HudsonPrivateSecurityRealm(false)
if (realm.getUser('admin') == null) {
    realm.createAccount('admin', password)
}
jenkins.setSecurityRealm(realm)
def policy = new FullControlOnceLoggedInAuthorizationStrategy()
policy.setAllowAnonymousRead(false)
jenkins.setAuthorizationStrategy(policy)
jenkins.setInstallState(InstallState.INITIAL_SETUP_COMPLETED)

def kubeconfig = home.resolve('bootstrap-kubeconfig')
if (java.nio.file.Files.exists(kubeconfig)) {
    def store = SystemCredentialsProvider.getInstance().getStore()
    if (store.getCredentials(Domain.global()).find { it.id == 'kubeconfig' } == null) {
        def credential = new FileCredentialsImpl(CredentialsScope.GLOBAL, 'kubeconfig',
            'Local k3d cluster for the delivery lab', 'config',
            SecretBytes.fromBytes(java.nio.file.Files.readAllBytes(kubeconfig)))
        store.addCredentials(Domain.global(), credential)
    }
    java.nio.file.Files.delete(kubeconfig)
}

def job = jenkins.getItem('go-no-go-dev')
if (job == null) {
    job = jenkins.createProject(WorkflowJob.class, 'go-no-go-dev')
}
def scm = new GitSCM('https://github.com/tawassulAkbr/Go-No-Go.git')
def branches = GitSCM.class.getDeclaredField('branches')
branches.setAccessible(true)
branches.set(scm, [new BranchSpec('*/dev')])
def definition = new CpsScmFlowDefinition(scm, 'Jenkinsfile')
definition.setLightweight(false)
job.setDefinition(definition)
job.save()
jenkins.save()
println('Local Jenkins bootstrap complete: go-no-go-dev, admin login, kubeconfig credential')

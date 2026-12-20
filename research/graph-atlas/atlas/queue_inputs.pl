use strict;
use warnings;
my $root=shift or die "expected a directory with continuum.git";
$ENV{GIT_NO_LAZY_FETCH}=1;
$ENV{GIT_NO_REPLACE_OBJECTS}=1;
open my $pairs,'<','results/twelfth-pairs.csv' or die $!;
my @rows=grep {/^CONTINUUM-1988,continuum,/} <$pairs>;
die "pin" unless @rows==1;
my ($parent,$fix)=(split /,/,$rows[0])[6,7];
my $src='continuum-core/src/main/java/org/apache/maven/continuum';
sub git {
    open my $h,'-|','git','-C',"$root/continuum.git",@_ or die $!;
    local $/;
    my $out=<$h>;
    close $h or die "@_";
    return $out;
}
die "parent" unless git('rev-parse',"$fix^1") eq "$parent\n";
my @shared=qw(scm/queue/PrepareBuildProjectsTask scm/queue/PrepareBuildProjectsTaskExecutor core/action/AbstractContinuumAction);
my %checks=(
    $shared[0]=>['this.projectsBuildDefinitionsMap = projectsBuildDefinitionsMap;', 'return projectsBuildDefinitionsMap;'],
    $shared[1]=>['prepareTask.getProjectsBuildDefinitionsMap()', 'projectsBuildDefinitionsMap.keySet()',
        'Map context = new HashMap()', 'for ( Integer projectId : projectsId )',
        'context = initializeContext( projectId, buildDefinitionId )', 'startPrepareBuild( context )',
        'finally', 'endPrepareBuild( context )', 'projectScmUrl.contains( projectScmRoot.getScmRootAddress() )',
        'context.put( AbstractContinuumAction.KEY_PROJECT_SCM_ROOT, projectScmRoot )',
        'private void startPrepareBuild', 'AbstractContinuumAction.getProjectScmRoot( context )',
        'private void endPrepareBuild', 'AbstractContinuumAction.getProjectScmRoot( context )'],
    $shared[2]=>['KEY_PROJECT_SCM_ROOT = "projectScmRoot"', 'getObject( context, KEY_PROJECT_SCM_ROOT )',
        'if ( !context.containsKey( key ) )', q{throw new RuntimeException( "Missing key '" + key + "'." )}]
);
print "revision,file,blob,checks\n";
for my $name (@shared,'DefaultContinuum') {
    my $file="$src/$name.java";
    my $before;
    for my $rev ($parent,$fix) {
        my $version=$rev eq $fix ? 'fix' : 'parent';
        chomp(my $id=git('rev-parse',"$rev:$file"));
        my $body=git('cat-file','blob',$id);
        my @required;
        if ($name eq 'DefaultContinuum') {
            if ($rev eq $fix) {
                @required=('buildProject( projectId, buildDefinitionId, ContinuumProjectState.TRIGGER_FORCED )',
                    'projectsBuildDefinitionsMap.put( projectId, buildDef.getId() )',
                    'prepareBuildProjects( projectsBuildDefinitionsMap, trigger )',
                    'projectsBuildDefinitionsMap.put( projectId, buildDefinitionId )',
                    'prepareBuildProjects( projectsBuildDefinitionsMap, trigger )');
                die "empty constructor still present" if $body=~/new HashMap<Integer, Integer>\( projectId,/;
            } else {
                @required=('new HashMap<Integer, Integer>( projectId, buildDefinitionId )',
                    'prepareBuildProjects( projectsAndBuildDefinitionsMap, ContinuumProjectState.TRIGGER_FORCED )',
                    'new HashMap<Integer, Integer>( projectId, buildDef.getId() )',
                    'prepareBuildProjects( projectsBuildDefinitionsMap, trigger )');
            }
            push @required,'new PrepareBuildProjectsTask( projectsBuildDefinitionsMap, trigger )',
                'taskQueueManager.getPrepareBuildQueue().put( task )';
        } else {
            @required=@{$checks{$name}};
            $before//=$id;
            die "$file changed" unless $id eq $before;
        }
        my $offset=0;
        for my $literal (@required) {
            my $pos=index($body,$literal,$offset);
            die "$name $version missing $literal" if $pos<0;
            $offset=$pos+length($literal);
        }
        print join(',',$version,$file,$id,scalar @required),"\n";
    }
}

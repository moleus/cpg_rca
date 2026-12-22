use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(load_json log_lines digest);
use AtlasTables qw(rows index_by);
use Digest::SHA qw(sha1_hex);

my $root=shift or die "expected eleventh input directory";
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my $pairs=index_by('results/eleventh-pairs.csv','issue');
my $groups=index_by('results/strict-depth.csv','issue');
my $main='java/modules/core/src/main/java/org/apache/synapse';
my $aux=$main=~s|core|extensions|r;
my $test=$main=~s|src/main|src/test|r;
my $http='java/modules/transports/src/main/java/org/apache/axis2/transport/nhttp';
my %targets;
for my $t (rows('whole/results/eleventh/targets.tsv.gz')) {
    push @{$targets{$t->{issue}}},$t->{method};
}
my %description;
for my $page (sort glob "$root/jira/SYNAPSE/*.json") {
    for my $record (@{load_json($page)->{issues}}) {
        my $k=$record->{key};
        next unless $k=~/^SYNAPSE-(131|136|692|887)$/;
        die "Jira $k" if exists $description{$k} or digest($record->{fields}) ne $pairs->{$k}{fields_sha256};
        $description{$k}=$record->{fields}{description};
    }
}
die "reports" unless keys(%description)==4;

sub git {
    open my $h,'-|','git','-C',"$root/synapse.git",@_ or die $!;
    local $/;
    my $value=<$h>;
    close $h or die "git @_";
    return $value;
}
sub source {
    my ($rev,$path,$oid)=@_;
    die "path $path" unless git('rev-parse',"$rev:$path.java") eq "$oid\n";
    my $bytes=git('cat-file','blob',$oid);
    die "object $oid" unless sha1_hex("blob ".length($bytes)."\0".$bytes) eq $oid;
    $bytes=~s/\r\n/\n/g;
    return $bytes;
}
sub verify {
    my ($s,@tests)=@_;
    for my $re (@tests) {
        die "$re" unless $s=~$re;
    }
}
my @rows;
sub changed {
    my ($id,$file,$range,$before,$after,$effect,@patterns)=@_;
    my $k="SYNAPSE-$id";
    my $p=$pairs->{$k};
    my $g=$groups->{$k};
    die "pair $k" unless $p->{repo} eq 'synapse' && $g->{wave} eq 'eleventh' && $g->{group} ne 'near';
    my $method="$file.java:$range";
    die "label $method" unless (grep {$_ eq $method} @{$targets{$k}})==1;
    my $old=source($p->{parent},$file,$before);
    my $new=source($p->{fix},$file,$after);
    my ($lo,$hi)=$range=~/^(\d+)-(\d+) /;
    my $body=join "\n",(split /\n/,$old)[$lo-1..$hi-1];
    verify($body,$patterns[0]);
    verify($new,$patterns[1]);
    my @lines=log_lines($description{$k});
    die "lines $k" unless @lines==$p->{logs};
    my @hits=grep {$_=~$patterns[2]} @lines;
    die "observations $method" unless @hits==$patterns[3];
    push @rows,join(',', $k,$range,$before,$after,$effect,scalar(@lines),scalar(@hits),@$g{qw(group registered agreement)});
}

verify($description{'SYNAPSE-131'},qr/DEBUG HeaderMediator Removing header/,qr/DEBUG ScriptMediator End : Script mediator true/);
changed(131,"$main/mediators/transform/HeaderMediator","67-159 mediate",
    qw(6d601399536e4c27390f6e6eef54ee6e1f1208c4 5206af0f6f1d15470f0d29641a9ee72c8e073590 remove_duplicate),
    qr/log.debug\("Removing header.*traceOrDebug\(traceOn, "Removing SOAP Header/s,
    qr/\A(?!.*log.debug\("Removing header).*traceOrDebug\(traceOn, "Removing SOAP Header/s,
    qr/HeaderMediator Removing header/,0);
changed(131,"$aux/mediators/bsf/ScriptMediator","145-183 mediate",
    qw(23fb1c6b9e1ea8b679e09271d39a498313fe1dd9 bb7fcab66d922174957a01acb962e4c84fcc1ca0 clarify_result),
    qr/End : Script mediator " \+ returnValue/,qr/End : Script mediator return value : " \+ returnValue/,
    qr/ScriptMediator End : Script mediator/,0);

verify($description{'SYNAPSE-136'},qr/java.io.IOException: An existing connection was forcibly closed/);
changed(136,"$http/LoggingNHttpServiceHandler","67-70 exception",
    qw(d320f8e935b45dd395ead9d81ee6a4df792a0c64 04297a501f073af1a3baa21e87176c9ea84412d3 lower_severity),
    qr/IOException.*log.error\("HTTP connection.*ex.getMessage/s,
    qr/getLog\(handler.getClass\(\)\).*contains\("forcibly closed"\).*log.debug\("HTTP connection.*else.*log.error/s,
    qr/ERROR ServerHandler HTTP connection/,1);

verify($description{'SYNAPSE-692'},qr/IllegalStateException: Shutdown in progress.*ApplicationShutdownHooks.remove.*Runtime.removeShutdownHook.*ListenerManager.stop.*ServerManager.shutdown/s);
changed(692,"$main/Axis2SynapseController","564-592 createNewInstance",
    qw(79f40c56d5bc72af40e18867d3ad01d68d3e4688 1e4a752f6720c484914475922346b4d7f767c8d6 reused_manager),
    qr/getListenerManager\(\);\s*if \(listenerManager == null\) \{[^}]*listenerManager.setShutdownHookRequired\(false\);\s*}/,
    qr/getListenerManager\(\);\s*if \(listenerManager == null\) \{[^}]*init\(configurationContext\);\s*}[^{}]*listenerManager.setShutdownHookRequired\(false\);/,
    qr/ERROR SynapseServer Error occurred while shutting down/,1);

my $p=$pairs->{'SYNAPSE-887'};
my $m="$main/mediators";
verify($description{'SYNAPSE-887'},qr/<target type="property" action="child" property="Action"/);
verify(join("\n",log_lines($description{'SYNAPSE-887'})),
    qr/LogMediator End .*PropertyMediator Setting property : Action at scope : default to : <axis:add.*EnrichMediator Start .*EnrichMediator End .*LogMediator Start /s);
verify(source($p->{parent},"$m/elementary/EnrichMediator","89f9026591a369245f0326e0bd0513615fac3cc2"),
    qr/boolean mediate\(MessageContext synCtx\).*traceOrDebug\("Start : Enrich mediator"\).*target.insert\(synCtx, sourceNodeList, synLog\).*traceOrDebug\("End : Enrich mediator"\)/s);
verify(source($p->{parent},"$m/builtin/PropertyMediator","02c3f97984b4820f79460204cd810056227843b9"),
    qr/Setting property .*synCtx.setProperty\(name, resultValue\)/s);
verify(source($p->{parent},"$m/builtin/LogMediator","8e96cc74c7044e4943c2f527fbf32471817a6202"),
    qr/private String getFullLogMessage.*append\("Envelope: "\).append\(synCtx.getEnvelope\(\)\)/s);
verify(source($p->{fix},"$test/mediators/elementary/EnrichMediatorTest","bcd09f333d3e5c860fff0bd6fad35d321e89ca13"),
    qr/target.setProperty\("foo"\).*target.setAction\(Target.ACTION_ADD_CHILD\).*setProperty\("foo", propElement\).*mediator.mediate.*getProperty\("foo"\).*assertEquals\("property", result.getLocalName\(\)\).*assertEquals\("test", result.getFirstElement\(\).getLocalName\(\)\)/s);
changed(887,"$main/config/xml/EnrichMediatorFactory","132-168 populateTarget",
    qw(562cf6f1ef5d3371d6e11c0be522bd5744e2f67c 0a67db9a57801ca157a4a70bd82437945f3a5788 clarify_config),
    qr/xpath attribute is required for CUSTOM type/,qr/property attribute is required for property type/,
    qr/property attribute is required/,0);
changed(887,"$m/elementary/Target","70-141 insert",
    qw(ff5611da3ad94ba79d1ceccb44848782ef835072 5f049b7024150d90bc9ef5037ced2091b8eacb18 preserve_container),
    qr/targetType == EnrichMediator.PROPERTY\) \{\s*assert property[^;]*;\s*synContext.setProperty\(property, sourceNodeList\);/,
    qr/ACTION_ADD_CHILD = "child".*getProperty\(property\).*propertyObj != null && ACTION_ADD_CHILD.equals\(action\).*insertElement\(sourceNodeList, documentElement, synLog\).*setProperty\(property, documentElement\).*e.addChild\(elem\)/s,
    qr/DEBUG - EnrichMediator (Start|End) : Enrich mediator/,2);

die "edits" unless @rows==6;
print "issue,method,before,after,effect,logs,matched_lines,group,case_registered,case_agreement\n";
print "$_\n" for @rows;

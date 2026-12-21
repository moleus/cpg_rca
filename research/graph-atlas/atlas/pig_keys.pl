use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use ApacheFields qw(digest);
use Digest::SHA qw(sha1_hex);
use JSON::PP qw(decode_json);

my ($cache,$blobs)=@ARGV;
die "expected fourteenth cache" unless defined $cache;
my ($pair)=grep { $_->{issue} eq 'PIG-913' } rows("results/fourteenth-pairs.csv");
my ($old,$new)=@$pair{qw(parent fix)};
my $dir="src/org/apache/pig/impl";
$ENV{GIT_NO_LAZY_FETCH}=1;
$ENV{GIT_NO_REPLACE_OBJECTS}=1;
sub command {
    open my $h,'-|',@_ or die $!;
    local $/;
    my $s=<$h> // '';
    close $h or die "@_";
    return $s;
}
sub git { command('git','-C',"$cache/pig.git",@_) }
sub source {
    my ($rev,$path)=@_;
    my $id=git('rev-parse',"$rev:$path");
    chomp $id;
    die $path unless $id=~/^[a-f0-9]{40}$/;
    my $s=defined $blobs && -f "$blobs/$id" ? command('cat',"$blobs/$id") : git('cat-file','blob',$id);
    die $id unless sha1_hex("blob ".length($s)."\0".$s) eq $id;
    return $s;
}
sub at {
    my ($s,$line,$needle)=@_;
    my $text=(split /\n/,$s)[$line-1];
    die "missing $line $needle" if !defined $text || index($text,$needle)<0;
}
my $jira=command('jq','-c','.issues[]|select(.key=="PIG-913")|.fields',sort glob "$cache/jira/PIG/*.json");
my $fields=decode_json($jira);
die 'pair' unless digest($fields) eq $pair->{fields_sha256} && git('rev-parse',"$new^") eq "$old\n";
my $text=$fields->{description};
die 'input' unless $text=~/AS \(s:chararray\).*?limit data 100.*?GROUP dataSmall by \$0/is;
die 'trace' unless $text=~/Caused by: java\.lang\.NullPointerException\s+at [^\n]+LOCogroup\.unsetSchema\(LOCogroup.java:359\).*?LogicalOptimizer\.optimize\(LogicalOptimizer.java:187\)/s;
my $logical="$dir/logicalLayer";
my $opt="$logical/optimizer";
my $cast=source($old,"$opt/TypeCastInserter.java");
at($cast,160,'flattens.add(false)');
at($cast,206,'LOForEach foreach');
at($cast,210,'insertAfter(lo, foreach, null)');
my $runner=source($old,"$opt/LogicalOptimizer.java");
at($runner,185,'transform(match)');
at($runner,187,'rebuildSchemas()');
my $before=source($old,"$opt/OpLimitOptimizer.java");
at($before,155,'if (!hasFlatten)');
at($before,162,'removeFromChain(limit, null)');
at($before,163,'insertBetween(prepredecessor, limit, predecessor, null)');
my $chain=source($old,"$opt/LogicalTransformer.java");
at($chain,242,'mPlan.remove(nodeToRemove)');
at($chain,246,'mPlan.connect(after, before)');
at($chain,253,'getGroupByPlans()).values()');
at($chain,267,'pfu.visit()');
my $method=join("\n",(split /\n/,$chain)[220..273]);
die 'old key repair' if $method=~/rewire\(|removeKey\(|switchGroupByPlanOp\(/;
my $fixer=source($old,"$logical/ProjectFixerUpper.java");
at($fixer,116,'p.setExpression(mNewNode)');
die 'indirect repair' if $fixer=~/removeKey\(|switchGroupByPlanOp\(/;
my $plan=source($old,"$dir/plan/OperatorPlan.java");
at($plan,191,'mToEdges.put(to, from)');
at($plan,290,'mToEdges.get(op)');
at($plan,666,'connect(pred, succ)');
at($plan,667,'succ.rewire(node, 0, pred, true)');
my $group=source($old,"$logical/LOCogroup.java");
at($group,81,'mPlan.getPredecessors(this)');
at($group,358,'input: getInputs()');
at($group,359,'mGroupByPlans.get(input)');
at($group,718,'mGroupByPlans.removeKey(previous)');
at($group,721,'mGroupByPlans.put(current, plans)');
at(source($old,"$dir/util/MultiMap.java"),98,'return mMap.get(key)');
my $after=source($new,"$opt/OpLimitOptimizer.java");
my @replacements=$after=~/mPlan\.removeAndReconnect\(limit\);/g;
die 'replacement' unless @replacements==3 && $after!~/removeFromChain\(/;
die 'obsolete' if source($new,"$opt/LogicalTransformer.java")=~/void removeFromChain\(/;
my $tests="test/org/apache/pig/test";
die 'existing' if source($old,"$tests/TestLogicalOptimizer.java")=~/testOPLimit10Optimizer/;
my $unit=source($new,"$tests/TestLogicalOptimizer.java");
at($unit,189,'testOPLimit10Optimizer()');
at($unit,190,'AS (s:chararray)');
at($unit,191,'limit A 100');
at($unit,192,'GROUP B by $0');
at($unit,193,'optimizePlan(plan)');
at($unit,194,'optlimitplan10.dot');
my $dot=source($new,"$tests/data/DotFiles/optlimitplan10.dot");
die 'plan' unless $dot=~/LOLoad\d+ -> (LOLimit\d+);.*?\1 -> (LOForEach\d+);.*?\2 -> LOCogroup\d+;/s;

print "scenario,predecessor,projection,group_key,lookup,reference_agrees,both_agree\n";
for my $s (qw(initial adjacency_only projection_only key_only both)) {
    my $input='limit';
    my $expression=$input;
    my %plans=($input=>\$expression);
    $input='foreach' unless $s eq 'initial';
    $expression=$input if $s eq 'projection_only' || $s eq 'both';
    $plans{$input}=delete $plans{limit} if $s eq 'key_only' || $s eq 'both';
    my $lookup=exists $plans{$input} ? 1:0;
    my $reference=$input eq $expression ? 1:0;
    my $ok=$lookup && $reference;
    die $s unless $ok==($s eq 'initial' || $s eq 'both');
    print join(',', $s,$input,$expression,keys(%plans),$lookup,$reference,$ok),"\n";
}

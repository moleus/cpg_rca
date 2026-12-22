use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
use ApacheFields qw(digest load_json);
use TypedContinuation qw(conversions);
my ($root)=@ARGV;
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my $pairs=index_by('results/fourteenth-pairs.csv','issue');
my $base='exec/java-exec/src/main/java/org/apache/drill/exec';
my %targets=(
    'DRILL-2590'=>[qw(8fc6612a0a04885ce71223ea027fbcc4165b885f d8652f265962a4b5765c302386c5186d277c89fb
        ea3155d9f96304b3dff9cb855a5382cdd83c0516 806104ae0072f3a8be4c23e7f07780b09dda34cc
        TestUnionAll fcf5c9f7d3fdbe7f0fb3763f784bcde6d334c682)],
    'DRILL-3554'=>[qw(f861586e827567aa3ecce16f661e593f1dc03635 3278d3e6419f4aee661c805d9d97b29bca611a46
        29dd6a5305679d778f4d3bb5032877b2f23de1c6 445568b8620b21d548e5d31455ebdb4f326677e3
        TestImplicitCasting ae94e36beeea5fe9d12b953174a8cc7e22d35c21)]
);
sub git {
    open my $h,'-|','git','-C',"$root/drill.git",@_ or die $!;
    local $/;
    my $v=<$h>;
    close $h or die "git @_";
    return $v;
}
sub source {
    my ($rev,$path,$blob)=@_;
    die "source $path" unless git('rev-parse',"$rev:$path") eq "$blob\n";
    return git('cat-file','blob',$blob);
}
sub parse {
    my ($rules,$order)=@_;
    my (%table,%keys,%precedence,%block);
    my ($n,$inside,$bucket)=(0,0,0);
    for (split /\n/,$rules) {
        ++$n;
        if (/^  private static void initTypeRules\(\) \{$/) { $inside=1; next }
        next unless $inside;
        last if /^  \}$/;
        next if /^\s*(?:\/\*\*.*\*\/|rules = new HashMap<MinorType, Set<MinorType>>\(\);|Set<MinorType> rule;)?\s*$/;
        if (/^\s*rule = new HashSet<MinorType>\(\);$/) {
            die "alias $n" if $bucket;
            $bucket=1;
        } elsif ($bucket && /^\s*rule\.add\(MinorType\.(\w+)\);$/) {
            $block{$1}=$n;
        } elsif ($bucket && /^\s*rules\.put\(MinorType\.(\w+), rule\);$/) {
            my $to=$1;
            die "duplicate key $n" if $keys{$to};
            $keys{$to}=$n;
            $table{"$_/$to"}=$block{$_} for keys %block;
            %block=();
            $bucket=0;
        } else {die "unparsed rule $n"}
    }
    die "rule count" unless !$bucket && keys(%keys)==28;
    my $p=0;
    for (split /\n/,$order) {
        next unless /precedenceMap\.put/;
        die "precedence" unless /precedenceMap\.put\(MinorType\.(\w+), i\s*\+=\s*2\);/ && !exists $precedence{$1};
        $precedence{$1}=($p+=2);
    }
    die "order" unless $p==66;
    return (\%table,\%precedence,\%keys);
}
sub resolve {
    my ($rules,$prec,$x,$y)=@_;
    return $x if $x eq $y;
    return $x if ($y eq 'NULL'||$rules->{"$y/$x"}) && $prec->{$x}>=$prec->{$y};
    return $y if ($x eq 'NULL'||$rules->{"$x/$y"}) && $prec->{$y}>=$prec->{$x};
    return 'mismatch';
}
my %observed;
for my $f (sort glob "$root/jira/DRILL/*.json") {
    for my $r (@{load_json($f)->{issues}}) {
        my $k=$r->{key};
        next unless $targets{$k};
        die "Jira $k" if $observed{$k} || digest($r->{fields}) ne $pairs->{$k}{fields_sha256};
        my $desc=$r->{fields}{description};
        my $c=conversions($desc);
        my %kind=map {$_=>1} @$c;
        my %line=map {$_=>1} ($desc=~/UnionAllRecordBatch\.doWork\(UnionAllRecordBatch\.java:(\d+)\)/g);
        die "diagnostic" unless keys(%kind)==1 && @$c==4 && keys(%line)==1;
        $observed{$k}=[split(/->/,$c->[0]),keys %line];
    }
}
print join(',',qw(issue left right throw_line rule_revision order_revision forward put_forward reverse put_reverse left_precedence right_precedence output tests changed changed_pairs)),"\n";
for my $k (sort keys %targets) {
    my ($from,$to,$frame)=@{$observed{$k}};
    my ($before,$after)=@{$pairs->{$k}}{qw(parent fix)};
    my ($old,$new,$priority,$caller,$test,$check)=@{$targets{$k}};
    my $testsrc=source($after,"exec/java-exec/src/test/java/org/apache/drill/$test.java",$check);
    my (@rules,@order,@put);
    for my $a (0,1) {
        my $rev=$a?$after:$before;
        my $resolver=source($rev,"$base/resolver/TypeCastRules.java",$a?$new:$old);
        my $order=source($rev,"$base/resolver/ResolverTypePrecedence.java",$a?$priority:'ea3155d9f96304b3dff9cb855a5382cdd83c0516');
        my $union=source($rev,"$base/physical/impl/union/UnionAllRecordBatch.java",$caller);
        my @lines=split /\n/,$union;
        die "call" unless $lines[$frame-1]=~/throw new SchemaChangeException/
            && $lines[$frame-2]=~/collector\.hasErrors/
            && $lines[$frame-3]=~/addCastExpression\(expr, outputFields\.get\(index\)\.getType/
            && $union=~/outputMinorType = TypeCastRules.getLeastRestrictiveType\(types\);/;
        die "predicate" unless $resolver=~/rules\.get\(to\)\.contains\(from\)/
            && $resolver=~/isCastable\(next, result\) && resultPrec >= nextPrec/
            && $resolver=~/isCastable\(result, next\) && nextPrec >= resultPrec/;
        ($rules[$a],$order[$a],$put[$a])=parse($resolver,$order);
    }
    die "domain" unless join(',',sort keys %{$order[0]}) eq join(',',sort keys %{$order[1]});
    if ($testsrc=~/assertEquals\(result, TypeProtos\.MinorType\.(\w+)\);/) {
        die "choice" unless resolve($rules[1],$order[1],$from,$to) eq $1;
    } else {
        die "exception" unless $testsrc=~/\@Test\(expected = RpcException.class\).*?\n\s*public void testUnionAllImplicitCastingFailure/;
    }
    for my $a (0,1) {
        for my $b (0,1) {
            my ($table,$priority)=($rules[$a],$order[$b]);
            my ($n,$changed)=(0,0);
            my @changes;
            for my $x (keys %$priority) {
                for my $y (keys %$priority) {
                    my $out=resolve($table,$priority,$x,$y);
                    my ($high,$low)=$priority->{$x}>$priority->{$y}?($x,$y):($y,$x);
                    my $alt=$x eq $y || $low eq 'NULL' || $table->{"$low/$high"} ? $high : 'mismatch';
                    die "asymmetric $x $y" unless $out eq $alt;
                    ++$n;
                    my $old=resolve($rules[0],$order[0],$x,$y);
                    if ($out ne $old) {
                        ++$changed;
                        push @changes,"$x+$y=$old>$out" if $x lt $y;
                    }
                }
            }
            die "incomplete" unless $changed==2*@changes;
            for my $pair ([$from,$to],[$to,$from]) {
                my ($x,$y)=@$pair;
                print join(',',$k,$x,$y,$frame,$a,$b,$table->{"$x/$y"}//0,$put[$a]{$y},
                    $table->{"$y/$x"}//0,$put[$a]{$x},@$priority{$x,$y},resolve($table,$priority,$x,$y),$n,$changed,join(" ",sort @changes)),"\n";
            }
        }
    }
}

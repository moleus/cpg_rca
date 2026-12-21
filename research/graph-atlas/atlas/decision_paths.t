use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use DecisionSource qw(decisions);
use AtlasTables qw(rows index_by);
use List::Util qw(sum);
my @chain=(
    [0,'null',24,'call/error'],
    [1,'control',23,'guard/if'],
    [2,'condition',23,'op/LOGICAL_COMPLEMENT'],
    [3,'transform',23,'call/valid'],
    [4,'return',12,'result/valid'],
    [5,'yield',13,'call/matches'],
    [6,'return',2,'result/matches'],
    [1,'operand',24,'call/detail'],
    [8,'return',9,'result/detail']
);
my $digest='a' x 64;
my $graph=join('',map {"P\t3\t$_\t$chain[$_-1][0]\t$chain[$_-1][1]\t$_\@X.java:$chain[$_-1][2]/$chain[$_-1][3]\n"} reverse 1..9)
    ."R\t1\tX.java:2-8 matches\nR\t2\tX.java:9-11 detail\nR\t3\tX.java:12-16 valid\n"
    ."S\tmethods\t3\nS\tvisited_log\t9\nS\tvisited_exact\t0\nD\t$digest\n";
sub parse {
    my $s=shift;
    open my $h,'<',\$s or die $!;
    my @res=decisions($h);
    close $h or die $!;
    return \@res;
}
my $r=parse($graph);
is_deeply($r,[[$digest,3,3,0,0,3],
    [3,2,9,'argument',1,0,1,'8.9'],
    [3,1,7,'predicate',1,2,2,'3.4.5.6.7'],
    [3,3,5,'predicate',1,2,1,'3.4.5']]);
is(parse($graph=~s{call/error}{call/info}r)->[0][5],0);
is(parse($graph=~s{call/error}{throw/throw}r)->[0][5],3);
is(parse($graph=~s/condition/operand/r)->[0][5],1);
is(parse($graph=~s/transform/use/r)->[0][5],3);
is(parse($graph=~s/transform/load/r)->[0][5],1);
is(parse($graph=~s/yield/operand/r)->[0][5],2);
is(parse($graph=~s/2-8 matches/2-8 other/r)->[0][3],1);
is(parse($graph=~s/2-8 matches/9-12 detail/r)->[0][4],1);
my $exact=$graph=~s/^P\t3/P\t4/gmr;
$exact=~s/log\t9\nS\tvisited_exact\t0/log\t0\nS\tvisited_exact\t9/;
is(parse($exact)->[2][0],4);
for my $invalid ($graph=~s/^D.*//mr,$graph=~s/visited_log\t9/visited_log\t8/r,
        $graph=~s/6\treturn/7\treturn/r,$graph=~s/6\treturn/44\treturn/r,
        $graph=~s/R\t2/R\t7/r,$graph.$graph) {
    eval {parse($invalid)};
    ok($@,'reject incomplete or inconsistent stream');
}
chdir "$FindBin::Bin/.." or die $!;
my $path="whole/results/SQOOP-1400.all.tsv.gz";
open my $g,'-|','gzip','-dc',$path or die $!;
my ($stats,@w)=decisions($g);
close $g or die $?;
is_deeply([@$stats[1..5]],[4955,151,0,0,8]);
is_deeply($w[1],[3,1894,37881,'predicate',67173,67168,2,'67169.67171.37931.38091.37881']);
open my $edges,'-|','gzip','-dc',$path or die $!;
my %expect;
for my $l (@w) {
    my (undef,$method,$node,undef,$root,$guard,undef,$tail)=@$l;
    $expect{"owner/$node/$method"}=1;
    my @path=($root,($guard ? $guard : ()),split /\./,$tail);
    for (1..$#path) { $expect{"edge/$path[$_]/$path[$_-1]"}=1 }
}
while (<$edges>) {
    next unless /\A[EN]\t/;
    my @f=split /\t/,$_,6;
    if ($f[0] eq 'E') { delete $expect{"edge/$f[1]/$f[2]"} }
    else { delete $expect{"owner/$f[1]/$f[4]"} }
}
close $edges or die $?;
is_deeply(\%expect,{},'each predecessor and method owner in the original dump');
my @traces;
for my $input ($path,'whole/results/new-methods/SQOOP-1400.all.tsv.gz') {
    open my $h,'-|','gzip','-dc',$input or die $!;
    my @data=decisions($h,5417);
    close $h or die $?;
    push @traces,\@data;
}
is_deeply($traces[0],$traces[1],'values-only release equals the full traversal');
my $prior=index_by('results/project-new.csv','issue');
my @history=rows('results/decision-history.csv');
is_deeply([sort map {$_->{issue}} @history],[sort keys %$prior]);
for my $row (@history) {
    my $ref=$prior->{$row->{issue}};
    is_deeply([@$row{qw(pool gold prior)}],[@$ref{qw(pool gold initialized)}]);
    for my $arm (qw(predicate forwarded argument)) {
        die $row->{issue} unless $row->{$arm}>0 && $row->{$arm}<=$row->{pool};
    }
}
my @totals;
for my $field (qw(pool gold results missing ambiguous links predicates forwarded_count arguments)) {
    push @totals,sum(map {$_->{$field}} @history);
}
is_deeply(\@totals,[492233,228,2891,0,0,23,21,5,2]);
for my $arm (qw(prior predicate forwarded argument)) {
    is(scalar(grep {$_->{$arm}<=10} @history),8);
    is(scalar(grep {($_->{$arm}<=10)!=($_->{prior}<=10)} @history),0);
}
done_testing;

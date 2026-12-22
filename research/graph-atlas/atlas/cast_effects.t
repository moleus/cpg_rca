use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
my $f='results/cast-effects.csv';
my $index=index_by($f,qw(issue left rule_revision order_revision));
my $paths=index_by('results/variable-returns.csv',qw(issue id));
my $scores=index_by('whole/results/pm-transfer/evaluation/signals.csv',qw(issue id));
is(scalar keys %$index,16,'two types, both orders, two states of each table');
for my $case (['DRILL-2590',7700,'BIT','BIGINT',229],['DRILL-3554',8468,'TIME','TIMESTAMP',228]) {
    my ($k,$id,$x,$y,$line)=@$case;
    is_deeply([@{$paths->{"$k/$id"}}{qw(steps static first_mismatch consistent)}],[24,1,1,26],"$k field");
    is_deeply([@{$scores->{"$k/$id"}}{qw(exact_reached wide_reached call_reached exact_q wide_q)}],
        [1,1,0,0,0],"$k paths before quantizing");
    for my $a (0,1) {
        for my $b (0,1) {
            my ($p,$q)=map {$index->{"$k/$_/$a/$b"}} ($x,$y);
            my $first=$x eq 'BIT';
            my $expect=$first ? 'BIGINT' : $b ? 'TIME' : $a ? 'mismatch':'TIMESTAMP';
            my $count=$first ? 12*$a : $b ? 4 : 2*$a;
            is_deeply([@$p{qw(right throw_line tests output changed)}],[$y,$line,1089,$expect,$count],"$k rules $a order $b");
            is_deeply([@$p{qw(forward reverse put_forward put_reverse left_precedence right_precedence output changed_pairs)}],
                [@$q{qw(reverse forward put_reverse put_forward right_precedence left_precedence output changed_pairs)}],"$k swap");
            is_deeply([!!$p->{forward},!!$p->{reverse}],[!!($first||!$a),!!(!$first||!$a)],"$k directions");
            my @pairs=split ' ',$p->{changed_pairs};
            is(2*@pairs,$count,"$k all affected pairs");
            is(scalar(grep {/\bBIGINT\b/} @pairs),0,"$k BIGINT");
        }
    }
}
done_testing();

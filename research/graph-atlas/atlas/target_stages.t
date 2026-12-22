use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
use List::Util qw(sum0);

for my $v(qw(twentieth twentyfirst)) {
    my $b=$v eq 'twentyfirst';
    for my $mode(qw(summary detail graph)) {
        my $file=$mode eq 'summary'?'target-stages':$mode eq 'detail'?'target-reports':'graph-stages';
        my @cmd=$mode eq 'graph'?('graph_stages.pl',$v):('target_stages.pl',$v,$mode);
        open my $h,'-|',$^X,"$FindBin::Bin/".shift(@cmd),@cmd or die;
        open my $f,'<',"results/$v-$file.csv" or die $!;
        local $/;
        is(<$h>,<$f>,"$v $mode");
        close $h or die;
    }
    my $all=index_by("results/$v-target-stages.csv",'group');
    my $panel=$all->{primary};
    my $intake=$all->{intake};
    my $model=$b?'state':'distant';
    is_deeply([@$intake{qw(reports projects files methods pool)}],
        $b?[178,31,92450,833836,834039]:[39,16,135937,1556961,1556961],"$v intake");
    is_deeply([@$panel{qw(reports projects need registered)},$panel->{$model}],
        $b?[5,2,4,2,2]:[3,2,3,1,1],"$v panel");
    is_deeply([@$intake{qw(gain loss)}],$b?[2,6]:[0,4],"$v changed hits");
    is_deeply([map {$all->{$_}{reports}} qw(unanchored audited_unanchored)],
        $b?[62,15]:[17,13],"$v no methods");
    for my $g(values %$all) {
        is($g->{registered}+$g->{gain},$g->{$model}+$g->{loss},"$g->{group} paired");
        is(sum0(@$g{qw(root both neither callOnly dataOnly)}),$g->{mapped},"$g->{group} routes");
        ok($g->{anyOrder}<=$g->{bestOrData} && $g->{bestOrData}<=$g->{bestOrEither}
            && $g->{bestOrEither}<=$g->{reports},"$g->{group} bounds");
    }
    for my $f(keys %$intake) {
        next if $f=~/^(group|projects|need)$/;
        is($all->{anchored}{$f}+$all->{unanchored}{$f},$intake->{$f},"$v intake $f");
        is($all->{primary_far}{$f}+$all->{primary_disconnected}{$f},$panel->{$f},"$v panel $f");
    }
}
done_testing;

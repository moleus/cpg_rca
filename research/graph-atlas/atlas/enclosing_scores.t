use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

for my $mode ('','details') {
    my $name='results/enclosing-sensitivity'.($mode?'-edits':'').'.csv';
    open my $h,'-|',$^X,"$FindBin::Bin/enclosing_scores.pl",$mode or die $!;
    open my $ref,'<',$name or die $!;
    is_deeply([<$h>],[<$ref>],$name);
    ok(close $h,'completed');
}
my $groups=index_by('results/enclosing-sensitivity.csv',qw(group model));
my $cases=index_by('results/enclosing-sensitivity-edits.csv',qw(issue model));
my $ids=index_by('whole/results/enclosing-ids.csv',qw(issue id));
is(scalar keys %$groups,21);
is(scalar keys %$cases,24);
is(scalar keys %$ids,120);
for my $r (values %$groups) {
    is($r->{published}-$r->{lost},0+$r->{direct});
    cmp_ok($r->{lost},'<=',$r->{changed});
    cmp_ok($r->{changed},'<=',$r->{labels}-$r->{kept});
}
for my $e (rows('results/enclosing.csv')) {
    next if $e->{classification} eq 'own';
    my $k=$e->{issue};
    for my $m (qw(initialized registered agreement)) {
        my $r=$cases->{"$k/$m"};
        is($ids->{"$k/$r->{removed}"}{method},"$e->{path}:$e->{start}-$e->{end} $e->{method}");
        is($r->{hit_lost},0+($r->{published}<=10 && $r->{direct}>10));
    }
}
my %new=('ARROW-17785'=>[11753,2571,2748],'WAVE-333'=>[20,14,14]);
for my $k (sort keys %new) {
    is_deeply([map {0+$cases->{"$k/$_"}{direct}} qw(initialized registered agreement)],$new{$k});
}
for my $m (qw(registered agreement)) {
    is_deeply([@{$groups->{"primary/$m"}}{qw(reports labels kept published direct)}],[6,11,10,1,0]);
    is($groups->{"history/$m"}{lost},0);
    is($groups->{"nineteenth_separate/$m"}{lost},2);
}
done_testing;

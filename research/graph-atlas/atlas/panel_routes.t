use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum0);

chdir "$FindBin::Bin/.." or die $!;
for my $file (qw(panel-routes panel-route-edits)) {
    open my $expected,'<',"results/$file.csv" or die $!;
    open my $actual,'-|',$^X,'atlas/panel_routes.pl',($file=~/edits/?('edits'):()) or die $!;
    local $/;
    is(scalar <$actual>, scalar <$expected>, "$file replays");
    close $actual or die $?;
    close $expected or die $!;
}
my $all=index_by('results/panel-routes.csv','issue');
my @d=grep {$_->{difficult}} values %$all;
my @edit=grep {$_->{difficult}} rows('results/panel-route-edits.csv');
sub repos {
    my %r=map {$_->{repo}=>1} @_;
    return scalar keys %r;
}
is_deeply([scalar(keys %$all),repos(values %$all),scalar @d,repos(@d),scalar @edit],[25,14,13,9,30],'disjoint panels');
is_deeply([@{$all->{'WAVE-333'}}{qw(reported rank calls difficult)}],[10,14,2,0],'remove outer-only label');
my @fields=qw(parsed methods pool labels old hard base_hit hit path same stack_same review_hit other_hit);
is_deeply([map {my $f=$_; sum0(map {$_->{$f}} @d)} @fields],
    [15362,146539,146539,30,24,6,4,4,5,2,2,2,1],'stages across the difficult subset');
my @cases=qw(old hard calls data);
is_deeply([map {my $f=$_; scalar grep {$_->{$f}>0} @d} @cases],[11,4,11,6],'reports reached');
is(scalar(grep {$_->{hit}!=$_->{base_hit}} @d),0,'same hit set');
is(scalar(grep {$_->{data}>0 && $_->{data}<=24} @edit),7,'short receiver routes');
is(scalar(grep {$_->{data}>0} @edit),8,'all distances');
is_deeply([sort map {$_->{issue}} grep {!$_->{hit} && $_->{data}<0} @d],
    [qw(EAGLE-471 GERONIMO-586 GUACAMOLE-942 GUACAMOLE-944 TRAFODION-5 TUSCANY-1939)],'unreached misses');
for my $limit (24,0) {
    for my $sensitivity (0,1) {
        my (%could,%hit);
        for my $r (@edit) {
            next if $sensitivity && $r->{role} ne 'ungraded' && $r->{role} ne 'behavior';
            $hit{$r->{issue}}=1 if $r->{rank}<=10;
            $could{$r->{issue}}=1 if $r->{rank}<=10 || ($r->{data}>0 && (!$limit || $r->{data}<=$limit));
        }
        is_deeply([scalar(keys %hit),scalar(keys %could)],$sensitivity?[3,5]:[4,7],"depth $limit sensitivity $sensitivity");
    }
}
done_testing;

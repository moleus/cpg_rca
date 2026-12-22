use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
use List::Util qw(sum);

my $path='results/behavior57.csv';
my $out=qx{$^X atlas/roles57.pl};
is($?,0,'audit exit');
open my $f,'<',$path or die $!;
is($out,do {local $/; <$f>},'complete replay');
my $table=index_by($path,'issue');
my @r=values %$table;
is(scalar @r,18,'original denominator');
is(scalar(grep {$_->{behavior}} @r),14,'assessable behavior');
my %expected=(edits=>39,hit=>6,reached=>8,reviewed=>16,behavior=>19,behaviorHit=>5,
    hasPath=>6,pathHit=>3,either=>8,interface=>1,origin=>1,combined=>10);
for my $col (sort keys %expected) {
    is(sum(map {$_->{$col}} @r),$expected{$col},$col);
}
for my $x (@r) {
    my $k=$x->{issue};
    ok(!$x->{behavior} || ($x->{reviewed} && $x->{rank}>=$x->{registered}),"$k nested");
    ok(!$x->{pathHit} || ($x->{hasPath} && $x->{behaviorHit}),"$k same method");
    ok(!$x->{hasPath} || ($x->{reached} && $x->{dataDepth}>0),"$k path");
}
is_deeply([sort map {$_->{issue}} grep {$_->{behavior} && !$_->{combined}} @r],
    [qw(EAGLE-491 GUACAMOLE-942 SENTRY-1265 TUSCANY-1939)],'unexplained by the union');
is_deeply([@{$table->{'EAGLE-491'}}{qw(registered rank reached hasPath)}],[5,16,1,0],'spelling fix');
is($table->{'STRATOS-849'}{dataDepth},41,'unbounded search');
is($table->{'SENTRY-169'}{calls},-1,'hit with neither route');
done_testing;

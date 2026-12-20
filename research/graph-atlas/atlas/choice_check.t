use strict;
use warnings;
use Test::More;
require './atlas/choice_check.pl';

my @r = map { +{id => $_, score => -$_, rank => $_, target => 0} } 1..10;
$r[9]{target} = 1;
ok(eval { check_top(\@r, 10); 1 });
ok(!eval { check_top(\@r, 11); 1 });
$r[9]{score} = -9;
ok(!eval { check_top(\@r, 10); 1 });
$r[8]{rank} = 10;
ok(eval { check_top(\@r, 10); 1 });
$r[8]{id} = 10;
ok(!eval { check_top(\@r, 10); 1 });
ok(eval { check_top([], 12); 1 });
ok(!eval { check_top([], 1); 1 });
ok(!eval { near(1.0, 1.01, 'mismatch'); 1 });
ok(!eval { near('NaN', 'NaN', 'invalid'); 1 });

my @cases = map { +{initialized => 3, flow => $_} } (0, 1, 10, 30, 31);
push @cases, {initialized => 20, flow => 3};
my %ref = (n=>6, need=>5, top1=>1, top3=>2, top10=>3, absent=>1, gains=>1,
    losses=>3, mrr30=>(1+1/3+1/10+1/30)/6);
ok(eval { check_group(\%ref, 'flow', @cases); 1 });
for my $k (sort keys %ref) {
    ok(!eval { check_group({%ref, $k => $ref{$k}+1}, 'flow', @cases); 1 }, $k);
}
done_testing;

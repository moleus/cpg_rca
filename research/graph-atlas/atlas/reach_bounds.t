use strict;
use warnings;
use Test::More;
use FindBin;
require "$FindBin::Bin/reach_bounds.pl";
my @modes=qw(values_targets receiver_targets deep_receiver_targets calls_targets backcall_targets
             bothcall_targets deep_bothcall_targets);
my @order=qw(values receiver deep forward reverse mixed long_call);
for my $bits (0..127) {
    my %r;
    my $first='no_connection';
    for my $i (reverse 0..$#modes) {
        $r{$modes[$i]}=($bits>>$i)&1;
        $first=$order[$i] if $r{$modes[$i]};
    }
    for my $pos (0,10,11) {
        $r{initialized}=$pos;
        is(route(\%r),$pos==10?'prior':$first,"$bits rank $pos");
    }
}
done_testing;

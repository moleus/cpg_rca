use strict;
use warnings;
use FindBin;
use lib $FindBin::Bin;
use TinkerRequest qw(incompatible);
use Test::More;

my $a="[WARN] ? - A timeout occurred during traversal evaluation of [RequestMessage{, requestId=abcd0000-0000-0000-0000-000000000001, op='bytecode', processor='traversal', args={}}] - consider increasing the limit given to evaluationTimeout";
my $b=$a=~s/0001,/0002,/r;
ok incompatible($a,$b);
ok incompatible($b,$a);
ok !incompatible($a,$a);
ok !incompatible($a,"[INFO] $b");
ok !incompatible($a,$b=~s/traversal/other/r);
ok !incompatible($a,$b=~s/0002,/000Z,/r);
ok !incompatible($a,$b=~s/abcd/0000/r=~s/0002,/0000,/r);
ok !incompatible($a,$b=~s/evaluationTimeout//r);
ok !incompatible($a,$a=~s/args=\{\}/args={requestId=abcd0000-0000-0000-0000-000000000002}/r);
done_testing;

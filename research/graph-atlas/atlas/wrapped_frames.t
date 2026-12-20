use strict;
use warnings;
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use WrappedFrames qw(body framed repaired);

for my $call ('p.Outer.run(Outer.java:49)', 'java.base/org.A$Inner.<init>(A.java:88)',
              'p.T.lambda$work$0(T.java:2)') {
    my $line = "        at $call";
    my @expected = framed($line);
    is scalar(@expected), 1;
    for my $n (1..length($call)-1) {
        my $broken = $line;
        substr($broken, 11+$n, 0) = "\r\n";
        my ($fixed,$steps) = repaired($broken);
        is scalar(@$steps), 1;
        is_deeply [framed($fixed)], \@expected;
        is scalar(@{(repaired($fixed))[1]}), 0;
    }
}
my ($full, $steps) = repaired(body("at p.A.&amp;lt;in\ni\nt&amp;gt;(A.j\nava:24)\nat p.B.foo(B.j\nava:10)"));
is scalar(@$steps), 2;
is_deeply [framed($full)], [['A','A',24],['B','foo',10]];
for my $broken ("p.A.\nfoo(A.java:26)", "at p.A.fo\n o(A.java:26)", "at p.A.fo\no(B.java:26)",
    "at p.A.fo\n\no(A.java:26)", "at p.A.fo\nat B.b(B.java:2)", "at p.A.fo\no(A.java:0)",
    "at p.A.foo(A.java:26)\nfoo(A.java:26)", "at p.A.fo\no(A.java:2147483648)") {
    my ($text, $steps) = repaired($broken);
    is $text, $broken;
    is scalar(@$steps), 0;
}
done_testing;

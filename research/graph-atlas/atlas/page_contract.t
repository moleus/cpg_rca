use strict;
use warnings FATAL => 'all';
use Test::More;
use List::Util qw(sum);
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use PageContract qw(contract);

my @all=rows('results/page-trials.csv');
is(scalar @all,800);
my (%seen,%cuts,%valid);
for my $t(@all) {
    my ($input,$plan,$branch,$policy)=@$t{qw(input returns branch policy)};
    my $k=join(' ',$branch,$policy);
    die if $seen{"$input $plan $k"}++;
    if ($input eq 'positive') {
        my @p=split m{/},$plan;
        is(sum(@p),8);
        ok(!grep {$_<=0} @p);
        my $mask=0;
        my $n=0;
        for(@p) {
            $n+=$_;
            $mask|=1<<($n-1) if $n<8;
        }
        die if $cuts{$k}{$mask}++;
        my $full=$k eq 'direct fix';
        is_deeply([@$t{qw(calls filled position stop missing_in_window)}],
            [$full ? scalar @p : 1,$full ? 8 : $p[0],$k eq 'direct parent' ? $p[0] : 8,'window',$full ? 0 : 8-$p[0]]);
        $valid{$k}+=($t->{missing_in_window}==0);
    } else {
        my $stop=$input eq 'zero' || ($input eq 'empty' && $policy eq 'parent') ? 'exception'
            : $k eq 'direct fix' && $input=~/eof$/ ? 'no_progress'
            : $k eq 'direct fix' && $input eq 'short_zero' ? 'exception'
            : $k eq 'switch fix' ? 'overflow' : 'window';
        is($t->{stop},$stop,"$k $input");
        is($t->{missing_in_window} eq '',$stop ne 'window');
    }
}
is(scalar keys %cuts,6);
for my $k(keys %cuts) {
    is_deeply([sort {$a<=>$b} keys %{$cuts{$k}}],[0..127]);
    is($valid{$k},$k eq 'direct fix' ? 128 : 1);
}
my @trace=rows('results/page-contract.csv');
is(scalar @trace,45);
my %refs=map {("$_->{stage} $_->{pc}"=>$_->{operand})} @trace;
is($refs{'helper 28'},'org/apache/hadoop/fs/FSDataInputStream read (Ljava/nio/ByteBuffer;)I');
is($refs{'helper 36'},'java/lang/UnsupportedOperationException [26 33)');
for my $pc(46,71) {
    is($refs{"helper $pc"},'org/apache/hadoop/fs/FSDataInputStream read ([B)I');
}
for my $pc(56,81) {
    is($refs{"helper $pc"},'java/nio/ByteBuffer put ([BII)Ljava/nio/ByteBuffer;');
}
is($refs{'helper 90'},'java/io/EOFException');
is($refs{'decode 25'},'parquet/bytes/BytesInput toByteBuffer ()Ljava/nio/ByteBuffer;');
is($refs{'window 8'},'java/nio/ByteBuffer position (I)Ljava/nio/Buffer;');
is($refs{'window 16'},'java/nio/ByteBuffer slice ()Ljava/nio/ByteBuffer;');
is($refs{'window 25'},'java/nio/ByteBuffer limit (I)Ljava/nio/Buffer;');
SKIP: {
    skip 'supply DRILL_ARTIFACTS to verify the six binary methods',16 unless $ENV{DRILL_ARTIFACTS};
    my $c=contract($ENV{DRILL_ARTIFACTS});
    for my $m(sort keys %$c) {
        my %hash=map {$_->{code_sha256}=>1} grep {$_->{stage} eq $m} @trace;
        is_deeply([keys %hash],[$c->{$m}{digest}]);
    }
    my $a=$c->{helper}{at};
    is_deeply($a->{23},[0x99,63]);
    is_deeply($a->{33},[0xa7,85]);
    is_deeply($a->{60},[0xa7,85]);
    is_deeply($a->{85},[0x15,4]);
    is_deeply($a->{87},[0x9a,100]);
    is_deeply([map {$a->{$_}} (31,49,74)],[[0x36,4],[0x36,4],[0x36,4]]);
    is_deeply([map {$a->{$_}[0]} (38,55,63,80)],[(0x1c)x4]);
    is_deeply([map {$c->{from}{at}{$_}[0]} (4,5,6)], [0x2a,0x1b,0x1c]);
    is_deeply([map {$c->{capture}{at}{$_}[0]} (5,10,15)], [0x2b,0x1c,0x1d]);
    is_deeply($c->{decode}{at}{4},[0xc6,52]);
}
done_testing;

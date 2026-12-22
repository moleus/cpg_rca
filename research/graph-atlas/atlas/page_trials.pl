use strict;
use warnings FATAL => 'all';

sub read_page {
    my ($branch,$policy,$size,@reads)=@_;
    my ($position,$filled,$calls)=(0,0,0);
    my $stop='window';
    while ($position<$size || (!$calls && $policy eq 'parent')) {
        my $n=shift @reads;
        die 'missing input' unless defined $n && $n>=-1 && $n<=$size-$position;
        $calls++;
        my $actual=$n>0 ? $n : 0;
        my $direct=$branch eq 'direct' || $branch eq 'switch' && $calls==1;
        my $copied=$direct ? $actual : $size;
        if ($position+$copied>$size) {
            $stop='overflow';
            last;
        }
        $position+=$copied;
        $filled+=$actual;
        if (!$n) {
            $stop='exception';
            last;
        }
        last if $policy eq 'parent';
        if ($n<0 && $position<$size) {
            $stop='no_progress';
            last;
        }
    }
    return ($calls,$filled,$position,$stop,$stop eq 'window' ? $size-$filled : '');
}

sub partitions {
    my ($size,@prefix)=@_;
    return [@prefix] unless $size;
    return map {partitions($size-$_,@prefix,$_)} 1..$size;
}

my @inputs=map {['positive',8,@$_]} partitions(8);
push @inputs,['empty',0,0],['zero',8,0],['eof',8,-1],['short_eof',8,3,-1],['short_zero',8,3,0],['changed_support',8,3,5];
print "input,capacity,returns,branch,policy,calls,filled,position,stop,missing_in_window\n";
for my $x(@inputs) {
    my ($type,$size,@plan)=@$x;
    my @branches=$type eq 'changed_support' ? ('switch') : qw(direct unsupported array);
    for my $branch(@branches) {
        for my $policy(qw(parent fix)) {
            my @out=read_page($branch,$policy,$size,@plan);
            print join(',',$type,$size,join('/',@plan),$branch,$policy,@out),"\n";
        }
    }
}

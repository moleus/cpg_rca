use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use ConsistentWalk qw(search);

sub solve {
    my ($edges,$start,$goal,$values,$limit)=@_;
    my %rev;
    for my $arc (@$edges) {
        my ($u,$v,$how)=@$arc;
        push @{$rev{$v}},[$u,$how];
    }
    my $found=search({$goal=>1},\%rev,{$start=>1},$values,1,$limit);
    return $found->{1}//[-1,0,''];
}

my @wrong=([1,2,'argument',5],[1,5,'operand'],[2,3,'use'],[3,4,'return']);
is(solve(\@wrong,1,4,0)->[0],-1);
is(solve(\@wrong,1,5,0)->[0],1);
my @store=(@wrong,[2,6,'store'],[6,3,'load']);
is(solve(\@store,1,4,0)->[0],4);
is(solve(\@store,1,4,0,3)->[0],-1);
my @cycle=(@wrong,[2,6,'store'],[6,2,'load']);
is_deeply(solve(\@cycle,1,4,0),[5,1,'1 2 6 2 3 4']);
is(solve([[1,2,'receiver']],1,2,1)->[0],-1);
is(solve([[1,2,'receiver']],1,2,0)->[0],1);
is(solve([[1,2,'argument',3],[1,3,'operand']],1,2,0)->[0],1);
is(solve([[1,2,'return']],1,2,0)->[0],1);

sub enumerate {
    my ($out,$at,$goal,$stack)=@_;
    return 0 if $at==$goal;
    my $best=-1;
    for my $e (@{$out->{$at}//[]}) {
        my (undef,$v,$how,$site)=@$e;
        my @s=@$stack;
        @s=() if $how eq 'store' || $how eq 'load';
        push @s,$site if $how eq 'argument';
        next if $how eq 'return' && @s && pop(@s)!=$v;
        my $d=enumerate($out,$v,$goal,\@s);
        $best=$d+1 if $d>=0 && ($best<0 || $d+1<$best);
    }
    return $best;
}

my @optional=([3,5,'return'],[3,6,'return'],[5,7,'use'],[6,7,'use'],
              [2,4,'store'],[4,6,'load'],[6,8,'return'],[7,8,'use']);
for my $mask (0..255) {
    my @edges=([1,2,'argument',7],[1,7,'operand'],[2,3,'argument',5],[2,5,'operand'],
        map { $optional[$_] } grep { $mask & (1<<$_) } 0..$#optional);
    my %out;
    push @{$out{$_->[0]}},$_ for @edges;
    for my $start (1..3) {
        is(solve(\@edges,$start,8,0)->[0],enumerate(\%out,$start,8,[]),"$mask from $start");
    }
}
done_testing;

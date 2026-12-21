package ConsistentWalk;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
our @EXPORT_OK=qw(search);

sub search {
    my ($roots,$rev,$owner,$values,$consistent,$limit)=@_;
    my @queue=map { 2*$_ } sort {$a<=>$b} keys %$roots;
    my %depth=map { $_=>0 } @queue;
    my (%result,%next);
    for (my $i=0;$i<@queue;++$i) {
        my $key=$queue[$i];
        my $v=$key>>1;
        my $d=$depth{$key};
        my $m=$owner->{$v};
        if ($d && $m && !exists $result{$m}) {
            my (%seen,@ids);
            for (my $step=$key; defined $step; $step=$next{$step}) {
                push @ids,$step>>1;
                $seen{$step>>1}=1;
            }
            die "distance" unless @ids==$d+1;
            $result{$m}=[$d,scalar(@ids)!=scalar(keys %seen)?1:0,join(' ',@ids)];
        }
        next if defined $limit && $d>=$limit;
        for my $arc (@{$rev->{$v}//[]}) {
            my ($w,$how)=@$arc;
            next if $values && ($how eq 'receiver' || $how eq 'unresolvedReceiver');
            next if $how eq 'voidReceiver' || $how eq 'indexedBuffer';
            my $pending=$key&1;
            if ($consistent) {
                next if $pending && $how eq 'argument';
                $pending=1 if $how eq 'return';
                $pending=0 if $how eq 'store' || $how eq 'load';
            }
            my $dest=2*$w+$pending;
            next if exists $depth{$dest};
            $depth{$dest}=$d+1;
            $next{$dest}=$key;
            push @queue,$dest;
        }
    }
    return \%result;
}
1;

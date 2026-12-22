use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);
my $file='results/bonus-ceiling.csv';
my @rows=rows($file);
my $idx=index_by($file,qw(issue model));
is(scalar keys %$idx,476,'two orders on 238 reports');
my @cols=qw(hit quarter half full half_call full_call unlimited_call half_second half_fifth half_tenth);
my @tie;
for my $s (@rows) {
    my ($r,$t)=@$s{qw(rank cutoff_rank)};
    push @tie,[$s->{issue},$s->{model},$t] if $t!=10;
    my $gain=sub {
        my ($bonus,$channel)=@_;
        return 0+(1/(10+$r)+$bonus/(10+$channel)>=1/(10+$t)-1e-14);
    };
    my $ok=0+($r<=10);
    my $bound=sub {return 0+($ok || $s->{call_targets} && $_[0])};
    my @v=($ok,$gain->(.25,1),$gain->(.5,1),$gain->(1,1),$bound->($gain->(.5,1)),
        $bound->($gain->(1,1)),$bound->(1),map {$gain->(.5,$_)} (2,5,10));
    die $s->{issue} unless join(',',@$s{@cols}) eq join(',',@v);
}
is_deeply(\@tie,[['SYNAPSE-887','registered',11]],'true tie at the cutoff');
sub compare {
    my ($model,$part,$expected)=@_;
    my @d=grep {$_->{model} eq $model && ($part eq 'history' ? $_->{overlap} ne 'development' : $_->{overlap} eq $part)} @rows;
    my @total=map {my $f=$_; sum map {$_->{$f}} @d} @cols;
    is_deeply([scalar @d,@total],$expected,"$model $part");
}
compare('registered','history',[228,75,100,159,228,154,212,212,138,117,101]);
compare('registered','disjoint',[157,53,72,117,157,112,144,144,102,86,72]);
compare('registered','development',[10,4,6,8,10,8,10,10,8,7,6]);
compare('initialized','history',[228,63,90,144,228,139,211,211,124,104,91]);
compare('initialized','disjoint',[157,47,64,105,157,101,144,144,93,76,65]);
compare('initialized','development',[10,4,4,7,10,7,10,10,7,6,4]);
done_testing();

use strict;
use warnings;
use List::Util qw(min max);

sub rows {
    my ($path,$each)=@_;
    open my $h,'<',$path or die "$path $!";
    chomp(my $header=<$h>);
    my @cols=split /,/,$header;
    while (<$h>) {
        chomp;
        my @v=split /,/,$_,-1;
        die "$path line $." unless @cols==@v && !/"/;
        my %r;
        @r{@cols}=@v;
        $each->(\%r);
    }
    close $h or die $!;
}

sub best {
    my ($c,$mode,$depth)=@_;
    return $c->{initialized} if $mode eq 'any' || $c->{initialized}<=10;
    my @ok=grep {$_->{$mode}>0 && $_->{$mode}<=$depth} @{$c->{targets}};
    return @ok ? min(map {$_->{prior_rank}} @ok) : undef;
}

my %cases;
rows('results/path-diagnosis.csv',sub {
    my $c=shift;
    die $c->{issue} if exists $cases{$c->{issue}};
    $cases{$c->{issue}}=$c;
});
my @modes=qw(original_base original_dispatch original_both chains_both);
for my $wave (qw(ninth tenth)) {
    rows("whole/results/$wave/elements/target-distances.csv",sub {
        my $r=shift;
        my $c=$cases{$r->{issue}} or die $r->{issue};
        die $r->{issue} unless $wave eq $c->{wave} && !$c->{seen}{$r->{id}}++
            && $r->{prior_rank}>0 && $r->{prior_rank}<=$c->{pool};
        for my $mode (@modes) {
            die $mode unless $r->{$mode}=~/^(?:-1|[1-9]\d*)$/;
        }
        push @{$c->{targets}},$r;
    });
}
for my $c (values %cases) {
    die $c->{issue} unless @{$c->{targets}}==$c->{gold}
        && min(map {$_->{prior_rank}} @{$c->{targets}})==$c->{initialized};
    for my $mode (qw(base dispatch both)) {
        die "$c->{issue} $mode" unless $c->{"$mode.targets"}==
            grep {$_->{"original_$mode"}>0} @{$c->{targets}};
    }
}
my @cuts=(10,20,50,100,200,500,1000,2000,5000);
print join(',',qw(group reports required mode depth possible min_k),map {"at_$_"} @cuts),"\n";
for my $group (qw(ninth tenth pooled)) {
    my @sample=grep {$group eq 'pooled' || $_->{wave} eq $group} values %cases;
    my $n=@sample;
    my $need=int((4*$n+4)/5);
    for my $mode ('any',@modes) {
        my %depth;
        if ($mode ne 'any') {
            for my $c (@sample) {
                for my $t (@{$c->{targets}}) {
                    $depth{$t->{$mode}}=1 if $t->{$mode}>0;
                }
            }
            $depth{24}=1;
        }
        my $previous;
        for my $d ((sort {$a<=>$b} keys %depth),'all') {
            my $limit=$d eq 'all' ? max(0,keys %depth) : $d;
            my @k=sort {$a<=>$b} grep {defined} map {best($_,$mode,$limit)} @sample;
            my $threshold=$k[$need-1];
            next unless $d eq 'all' || $d==24 || (defined $threshold && (!defined $previous || $threshold<$previous));
            $previous=$threshold;
            my @counts;
            for my $cut (@cuts) {
                push @counts,scalar grep {$_<=$cut} @k;
            }
            print join(',',$group,$n,$need,$mode,$d,scalar(@k),$threshold//'NA',@counts),"\n";
        }
    }
}

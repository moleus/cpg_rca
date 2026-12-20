use strict;
use warnings;
use List::Util qw(min sum0);

sub hit { $_[0]>0 && $_[0]<=10 ? 1:0 }
sub decide {
    my ($prior,$groups,$quota)=@_;
    my @active;
    for my $block (@$groups) {
        my @new=grep {$_->{prior}>10-$quota} @$block;
        last if @active+@new>$quota;
        push @active,@new;
    }
    my $displaced=grep {$_->{prior}>$prior} @active;
    my $selected=grep {$_->{target}} @active;
    return ($prior>0 && $prior+$displaced<=10 || $selected) ? 1 : 0;
}
return 1 if caller;
my @models=qw(plain residual joint rotated);
my %sizes=(ninth=>32,tenth=>41,eleventh=>45,twelfth=>26);
my (%cases,%evidence,%hits,%cap,%reach);
for my $wave (sort keys %sizes) {
    my $dir="whole/results/$wave";
    my $read=sub {
        my ($file,$sep,$callback)=@_;
        open my $h,'<',"$dir/$file" or die $!;
        chomp(my $first=<$h>);
        my @keys=split /$sep/,$first;
        while (<$h>) {
            chomp;
            my @vals=split /$sep/,$_,-1;
            die "$wave $file line $." unless @vals==@keys;
            my %r;
            @r{@keys}=@vals;
            $callback->($r{issue},\%r);
        }
    };
    my $count=0;
    $read->('residual.csv',',',sub {
        my ($k,$r)=@_;
        die "duplicate $k" if $cases{$k};
        $r->{wave}=$wave;
        $cases{$k}=$r;
        ++$count;
    });
    die "$wave reports" unless $count==$sizes{$wave};
    $read->('all-audit.csv',',',sub {
        my ($k,$r)=@_;
        return unless $r->{primary};
        die "$k graph" if exists $reach{$k} || !$cases{$k}
            || $cases{$k}{initialized}!=$r->{initialized} || $cases{$k}{repo} ne $r->{repo};
        $reach{$k}=0+!!$r->{deep_receiver_targets};
    });
    $read->('residual-links.tsv',"\t",sub {
        my ($k,$r)=@_;
        my $c=$cases{$k} // die "$k key";
        die "$k ledger" unless $c->{wave} eq $wave && $r->{prior}>0 && $r->{evidence}>0
            && $r->{prior}<=$c->{pool} && $r->{evidence}<=$c->{$r->{model}.'_matches'};
        push @{$evidence{$k}{$r->{model}}},$r;
    });
}
for my $k (sort keys %cases) {
    my $r=$cases{$k};
    my $prior=$r->{initialized};
    $cap{$k}=hit($prior);
    for my $m (@models) {
        my @matches=@{$evidence{$k}{$m}//[]};
        my @targets=grep {$_->{target}} @matches;
        my $best=min(map {$_->{evidence}} @targets)//0;
        die "$k $m targets" unless @targets==$r->{$m.'_targets'} && $best==$r->{$m.'_best'};
        $cap{$k}=1 if $m ne 'rotated' && hit($best);
        my %ties;
        for my $item (@matches) {
            push @{$ties{$item->{evidence}}},$item if hit($item->{evidence});
        }
        my (@blocks,$n);
        for my $pos (sort {$a<=>$b} keys %ties) {
            $n+=@{$ties{$pos}};
            die "$k $m incomplete rank block" unless $n==$pos;
            push @blocks,$ties{$pos};
        }
        for my $q (0..10) {
            my $ok=decide($prior,\@blocks,$q);
            die "$k $m base" if !$q && $ok!=hit($prior);
            die "$k outside cap" if $ok && !$cap{$k} && $m ne 'rotated';
            $hits{$k}{$m}{$q}=$ok;
        }
    }
}
my @dev=sort grep {$cases{$_}{wave} ne 'twelfth'} keys %cases;
sub tune {
    my ($m,$repo)=@_;
    my @train=grep {$cases{$_}{repo} ne $repo} @dev;
    my ($top,$choice)=(-1,0);
    for my $q (0..10) {
        my $n=sum0(map {$hits{$_}{$m}{$q}} @train);
        if ($n>$top) { ($top,$choice)=($n,$q) }
    }
    return $choice;
}
print "cohort,model,quota,reports,prior,hits,gains,losses,oracle_without_rotation,plus_unlimited,won,lost\n";
for my $group (qw(earlier twelfth)) {
    my @keys=sort grep {($group eq 'twelfth')==($cases{$_}{wave} eq 'twelfth')} keys %cases;
    my $prior=sum0(map {hit($cases{$_}{initialized})} @keys);
    my $cap=sum0(map {$cap{$_}} @keys);
    die "graph ledger" if grep {!exists $reach{$_}} @keys;
    my $broad=grep {$cap{$_} || $reach{$_}} @keys;
    for my $m (@models) {
        my %choice;
        for my $q (0..10,'blocked') {
            my (@wins,@losses);
            my $total=0;
            for my $k (@keys) {
                my $r=$cases{$k};
                my $take=$q eq 'blocked' ? ($choice{$r->{repo}}//=tune($m,$r->{repo})) : $q;
                my $ok=$hits{$k}{$m}{$take};
                $total+=$ok;
                push @wins,$k if $ok && !hit($r->{initialized});
                push @losses,$k if !$ok && hit($r->{initialized});
            }
            die "paired" unless $total==$prior+@wins-@losses;
            print join(',',$group,$m,$q,scalar @keys,$prior,$total,scalar @wins,scalar @losses,
                $cap,$broad,join(' ',@wins),join(' ',@losses)),"\n";
        }
    }
}

use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min sum0);

my @arms=qw(literal operation object rotate bounded);
my @variants=@arms[0..3];
my @models=('registered',@arms);
my @waves=qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth twentieth twentyfirst);

sub hit {0+($_[0]>0 && $_[0]<=10)}
sub flag {$_[0]?1:0}

sub check {
    my ($original,$pin,$r,$p,$edits,$actual)=@_;
    my $k=$original->{issue};
    die "$k order" unless $p->{order} eq $pin->{order} && $p->{pool}==$pin->{pool};
    die "$k report" unless $r->{repo} eq $original->{repo} && $r->{labels}==@$edits
        && @$edits==@$actual && $r->{labels}==$original->{labels} && $r->{registered}==$original->{registered};
    my %rank=map {$_->{id}=>$_->{registered}} @$edits;
    for my $h ('flags',@models) {
        die "$k digest $h" unless $p->{$h}=~/^[a-f0-9]{64}$/;
    }
    for my $e (@$actual) {
        my $prior=delete $rank{$e->{id}};
        die "$k rank" unless defined($prior) && $e->{registered}==$prior;
        for my $a (@models) {
            my $v=$e->{$a};
            die "$k $a bounds" unless $v=~/^[1-9]\d*$/ && $v<=$p->{pool};
            next if $a eq 'registered';
            my $f=$e->{($a eq 'bounded'?'operation':$a).'_flag'};
            die "$k flag" unless $f=~/^[01]$/;
            die "$k $a gain" if hit($v) && !hit($prior) && !$f;
            die "$k $a loss" if $v>$prior && $f && $a ne 'bounded';
        }
        die "$k protected" if $prior<=8 && $e->{bounded}>8;
        die "$k nested" unless $e->{literal_flag}<=$e->{operation_flag} && $e->{operation_flag}<=$e->{object_flag};
    }
    die "$k count" if %rank || $r->{marked}!=sum0(map {$_->{operation_flag}} @$actual);
    for my $a (@models) {
        my $best=@$actual ? min(map {$_->{$a}} @$actual) : 0;
        die "$k $a" unless $r->{$a}==$best;
    }
    die "$k mass" unless $p->{literal_n}<=$p->{operation_n} && $p->{operation_n}<=$p->{object_n}
        && $p->{operation_n}==$p->{rotate_n} && $p->{object_n}<=$p->{pool};
    for my $a (@variants) {
        my $n=$p->{$a.'_n'};
        die "$k $a mass" unless sum0(map {$_->{$a.'_flag'}} @$actual)<=$n;
        die "$k $a inactive" unless $n || $p->{$a} eq $p->{registered};
    }
    die "$k bounded inactive" unless $p->{operation_n} || $p->{bounded} eq $p->{registered};
}

sub by_issue {
    my %data;
    push @{$data{$_->{issue}}},$_ for rows($_[0]);
    return \%data;
}

sub audit {
    my $schema=index_by("results/service-contracts.csv",qw(wave issue));
    my $old=index_by("results/writer-opportunities.csv",qw(wave issue));
    my $new=index_by("results/twentyfirst-target-reports.csv",'issue');
    my %stats;
    my @cols=(qw(reports pool labels active promoted marked tagged registered ceiling),
              map {($_,$_.'_gain',$_.'_loss')} @arms);
    for my $w (@waves) {
        my $last=$w eq 'twentyfirst';
        my $past=!$last && $w ne 'twentieth';
        my $root="whole/results";
        my $file="$root/operations46/$w";
        my $before=$last ? "$root/$w/evaluation/" : "$root/state-replay/$w-";
        my $cases=index_by($before.($last?'cases':'paired').'.csv','issue');
        my $pins=index_by($last ? "$root/$w/body.csv" : $before.'receipts.csv','issue');
        my $first=by_issue($before.'edits.csv');
        my $reports=index_by("$file-reports.csv",'issue');
        my $receipts=index_by("$file-receipts.csv",'issue');
        my $actual=by_issue("$file-edits.csv");
        for my $k (sort keys %$cases) {
            my $c=$cases->{$k};
            my $r=delete $reports->{$k};
            my $p=delete $receipts->{$k};
            my $pin=delete $pins->{$k};
            my $x=$last ? delete $new->{$k} : delete $old->{"$w/$k"};
            my $s=$schema->{"$w/$k"};
            die "$k inputs" unless $p && $r && $pin && $x && $s && $x->{repo} eq $s->{repo}
                && $c->{repo} eq $x->{repo} && hit($c->{registered})==$x->{registered};
            if ($last) {
                $c->{labels}=$c->{mapped};
                die "$k rows" unless $pin->{rows}==$c->{pool};
                $pin->{pool}=$c->{pool};
            }
            check($c,$pin,$r,$p,delete($first->{$k})||[],delete($actual->{$k})||[]);
            my @groups=('all',$past?'history':$w);
            if ($past && $x->{difficult}) {
                push @groups,'difficult';
                push @groups,'separate' if $x->{separate};
                push @groups, $x->{both_channels}?'both':$x->{only_receiver}?'receiver':$x->{only_writer}?'writer':'neither';
                push @groups,'uncovered' unless $x->{list_path_bound};
            }
            if ($last) {
                push @groups,'primary' if $x->{primary};
                push @groups,'newSeparate' if $x->{audited};
            }
            my $base=hit($r->{registered});
            my %t=(reports=>1,pool=>$p->{pool},labels=>$r->{labels},active=>flag($p->{operation_n}),
                promoted=>$p->{operation_n},marked=>$r->{marked},tagged=>flag($r->{marked}),
                registered=>$base,ceiling=>flag($base || $r->{marked}));
            for my $a (@arms) {
                my $h=hit($r->{$a});
                @t{$a,$a.'_gain',$a.'_loss'}=($h,flag($h && !$base),flag(!$h && $base));
            }
            for my $g (@groups) {
                for my $part ('total',$s->{total}?'schema':'none') {
                    my $d=$stats{"$g,$part"}||={};
                    $d->{$_}+=$t{$_} for @cols;
                }
            }
        }
        die "$w extra" if %$receipts || %$reports || %$actual || %$first || %$pins;
    }
    die "missing" if %$old || %$new;
    my %counts=(all=>445,history=>228,difficult=>145,separate=>101,primary=>5,
                twentieth=>39,twentyfirst=>178,uncovered=>38,newSeparate=>58);
    for my $g (keys %counts) {
        die "$g count" unless $stats{"$g,total"}{reports}==$counts{$g};
    }
    die "totals" unless $stats{"all,total"}{labels}==1687 && $stats{"all,total"}{pool}==5550772;
    print join(',',qw(group contracts),@cols),"\n";
    for my $key (sort keys %stats) {
        print join(',',$key,@{$stats{$key}}{@cols}),"\n";
    }
}

audit() unless caller;
1;

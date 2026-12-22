use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use List::Util qw(min);
use AtlasTables qw(rows index_by);
use Choose63 qw(hit);

sub path_kind {
    my ($e)=@_;
    my $s=$e->{seq};
    my @ids=split / /,$e->{ids};
    my %seen;
    die 'walk' unless $s=~/^[UD]*$/ && $e->{clean}=~/^[01]$/ &&
        length($s)==($e->{call}>0 && $e->{call}<=24 ? $e->{call} : 0);
    die 'chain' if grep {$_!~/^[1-9]\d*$/ || $seen{$_}++} @ids;
    die 'end' if @ids && (@ids!=1+length($s) || $ids[-1]!=$e->{id});
    die 'missing chain' if !@ids && ($s ne '' || $e->{clean});
    my $kind=!length($s) ? 'none' : $s=~/^(D+|U+)$/ ? 'direct' :
        $s=~/^U+D+$/ ? 'siblings' : $s=~/^D+U+$/ ? 'shared' : 'multi';
    die 'shape' unless $kind eq $e->{shape};
    my $mark=($kind eq 'siblings' && $e->{clean} && $e->{data}==-1 && length($s)>=3) ? 1 : 0;
    die 'mask' unless $e->{selected}==$mark;
    return $kind;
}

my @old=qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth);
my $d=index_by('results/directions67.csv','issue');
my $routes=index_by('whole/results/routes/inventory.csv','issue');
return 1 if caller;
my %calls;
for my $e (rows("whole/results/distance-transfer/edits.csv")) {
    next unless $e->{model} eq 'registered';
    my $k="$e->{issue}/$e->{id}";
    die $k if exists $calls{$k};
    $calls{$k}=$e->{depth};
}
die 'original calls' unless keys(%calls)==1027;
my %arms=(producers66=>[qw(producer root file other same shift)],
          turns67=>[qw(siblings shared multi production shift)]);
my @out=qw(test panel group arm reports edits active markedEdits markedReports ceiling before hits gained lost editBefore editHits editGains editLosses gains losses);
print join(',',@out),"\n";
for my $test (qw(producers66 turns67)) {
    my $turn=$test eq 'turns67';
    my @arms=@{$arms{$test}};
    for my $panel ($turn ? ('historical') : ('historical','recent')) {
        my $old=$panel eq 'historical';
        my %group;
        for my $w ($old ? @old : qw(twentieth twentyfirst)) {
            my $b="whole/results/anchors60/$w";
            my $n="whole/results/$test/$w";
            my $p=index_by("$b-proofs.csv",'issue');
            my $q=index_by("$n-proofs.csv",'issue');
            my $r=index_by("$b-reports.csv",'issue');
            my $ed=index_by("$b-edits.csv",qw(issue id));
            my %labels;
            for my $e (rows("$n-edits.csv")) {
                my $i="$e->{issue}/$e->{id}";
                my $a=delete $ed->{$i} or die $i;
                die "edit $i" if grep {$e->{$_} ne $a->{$_}} qw(wave distant data);
                die 'mark' unless $e->{selected}=~/^[01]$/;
                if ($turn) {
                    die "call $i" unless delete($calls{$i})==$e->{call};
                    path_kind($e);
                } elsif ($old) {
                    die "depth $i" unless $calls{$i}==$e->{call};
                }
                push @{$labels{$e->{issue}}},$e;
            }
            for my $a (rows("$n-reports.csv")) {
                my $k=$a->{issue};
                my $prior=delete $r->{$k} or die $k;
                my $u=delete $p->{$k} or die $k;
                my $v=delete $q->{$k} or die $k;
                die "pool $k" if grep {$u->{$_} ne $v->{$_}} qw(wave order pool distant);
                die "meta $k" if grep {$prior->{$_} ne $a->{$_}} qw(wave repo separate labels difficult distant);
                die "graph $k" if $turn && $v->{graph} ne $routes->{$k}{graph};
                die "rotation $k" unless $a->{$arms[0].'N'}==$a->{shiftN};
                my @e=@{delete $labels{$k}//[]};
                die "labels $k" unless @e==$a->{labels};
                for my $arm ('distant',@arms) {
                    my $best=min(map {$_->{$arm}} @e)//0;
                    die "$arm $k" unless $best==$a->{$arm} && $v->{$arm}=~/^[0-9a-f]{64}$/;
                    die "rank $k" if grep {$_->{$arm}<1 || $_->{$arm}>$v->{pool}} @e;
                    next if $arm eq 'distant';
                    die "empty $arm" if !$a->{$arm.'N'} && $v->{$arm} ne $v->{distant};
                }
                $a->{edits}=\@e;
                my $marked=grep {$_->{selected}} @e;
                die "selection $k" if $marked>$a->{$arms[0].'N'} || (!$turn && !!$marked!=!!$a->{marked});
                push @{$group{all}},$a;
                next unless $a->{difficult};
                push @{$group{hard}},$a;
                push @{$group{separateHard}},$a if $a->{separate};
                next unless $old;
                my $z=$d->{$k} or die $k;
                die "mixed $k" unless $z->{mixed}==grep {$_->{call}>0 && $_->{call}<=24} @e;
                die "deep $k" unless $z->{long}==grep {$_->{call}>0} @e;
                next unless $z->{callOnly};
                push @{$group{callOnly}},$a;
                push @{$group{separateCallOnly}},$a if $a->{separate};
            }
            die "missing $w" if keys %labels || keys %$ed || keys %$p || keys %$q || keys %$r;
        }
        die 'cohort' unless @{$group{all}}==($old ? 228 : 217) && @{$group{hard}}==($old ? 145 : 8);
        die 'historical' if $old && (@{$group{separateHard}}!=101 || @{$group{callOnly}}!=41 || @{$group{separateCallOnly}}!=32);
        for my $g (sort keys %group) {
            my @rr=@{$group{$g}};
            my @ee=map {@{$_->{edits}}} @rr;
            my %mark=map {$_->{issue}=>1} grep {$_->{selected}} @ee;
            my $ceiling=grep {$mark{$_->{issue}} || hit($_->{distant})} @rr;
            for my $arm (@arms) {
                my @gain=sort map {$_->{issue}} grep {!hit($_->{distant}) && hit($_->{$arm})} @rr;
                my @loss=sort map {$_->{issue}} grep {hit($_->{distant}) && !hit($_->{$arm})} @rr;
                my $before=grep {hit($_->{distant})} @rr;
                my $hits=grep {hit($_->{$arm})} @rr;
                my $active=grep {$_->{$arm.'N'}} @rr;
                my $eb=grep {hit($_->{distant})} @ee;
                my $eh=grep {hit($_->{$arm})} @ee;
                my $eg=grep {!hit($_->{distant}) && hit($_->{$arm})} @ee;
                my $el=grep {hit($_->{distant}) && !hit($_->{$arm})} @ee;
                my $selected=grep {$_->{selected}} @ee;
                die 'bound' if $arm eq $arms[0] && (grep {!$mark{$_}} @gain);
                print join(',',$test,$panel,$g,$arm,scalar @rr,scalar @ee,$active,$selected,scalar keys %mark,
                    $ceiling,$before,$hits,scalar @gain,scalar @loss,$eb,$eh,$eg,$el,"@gain","@loss"),"\n";
            }
        }
    }
}
die 'missing replay' if keys %calls;

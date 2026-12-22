use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Choose63 qw(hit arms);
use List::Util qw(sum min);
my $f=index_by('results/target-families.csv','issue');
my $paths=index_by('results/consistent-targets.csv','issue','id');
my (%groups,%edits);
for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth)) {
    for my $e (rows("whole/results/prefix56/$w-edits.csv")) {
        my $p=delete $paths->{"$e->{issue}/$e->{id}"} or die $e->{issue};
        die "path $e->{issue}" unless $w eq $p->{wave} && $e->{wave} eq $w
            && $p->{original} eq $e->{data} && $p->{rank} eq $e->{registered};
        die 'incompatible distances' if $p->{consistent}>=0 &&
            ($e->{data}<0 || $p->{consistent}<$e->{data});
        $e->{checked}=$p->{consistent};
        $e->{crossed}=$p->{first_mismatch};
        push @{$edits{$e->{issue}}},$e;
    }
}
my @columns=qw(reports needed edits distant common any8 any10 missing checked unchecked calls isolated
                checked24 crossedFirst priorMissing priorPartial);
for my $r (rows("results/chooser63.csv")) {
    next unless $r->{cohort} eq 'earlier';
    my $k=$r->{issue};
    my $t=delete $f->{$k} or die $k;
    my @e=@{delete $edits{$k} // []};
    die "labels $k" unless $t->{repo} eq $r->{repo} && $t->{wave} eq $r->{wave}
        && $t->{registered} eq $r->{registered} && @e==$t->{gold} && @e==$r->{labels}
        && ($t->{overlap} eq 'disjoint')==$r->{separate};
    my %best=map {my $a=$_; $a=>(min(map {$_->{$a}} @e)//0)} arms(),qw(common common5);
    die "ranks $k" if grep {$best{$_}!=$r->{$_}} arms();
    die "oracle $k" unless $r->{any10}==!!(grep {hit($_)} values %best);
    next unless $r->{difficult};
    my $checked=grep {$_->{checked}>=0} @e;
    my $path=grep {$_->{data}>=0} @e;
    my $gap=$checked ? 'checked' : $path ? 'unchecked' : $t->{call} ? 'calls' : 'isolated';
    die "graph $k" unless $checked==$t->{consistent} && $path==$t->{path};
    for my $g ('all',$r->{separate} ? 'separate' : 'related', 'type-'.$t->{family}, 'roots-'.$r->{kind}) {
        my $a=($groups{$g}//={});
        $a->{reports}++;
        $a->{edits}+=@e;
        $a->{distant}+=hit($r->{distant});
        $a->{common}+=hit($best{common});
        $a->{any8}+=$r->{any8};
        $a->{any10}+=$r->{any10};
        next if $r->{any10};
        $a->{missing}++;
        $a->{$gap}++;
        $a->{checked24}++ if grep {$_->{checked}>=0 && $_->{checked}<=24} @e;
        $a->{crossedFirst}++ if grep {$_->{crossed}} @e;
        $a->{priorMissing}++ if !$t->{retrieved};
        $a->{priorPartial}++ if $t->{retrieved} && $t->{retrieved}<@e;
    }
}
die 'leftover labels' if keys %$f || keys %edits;
print join(',', 'group',@columns),"\n";
for my $g (sort keys %groups) {
    my $a=$groups{$g};
    $a->{needed}=int((4*$a->{reports}+4)/5);
    die $g unless ($a->{missing}//0)==sum(map {$a->{$_}//0} qw(checked unchecked calls isolated));
    print join(',',$g,map {$a->{$_}//0} @columns),"\n";
}

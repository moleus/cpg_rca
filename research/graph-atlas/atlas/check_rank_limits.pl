use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);
my $root='whole/results';
my @arms=qw(initialized supplied flow mass boundary body_mass body_boundary);
my @bounds=qw(core seven wider equal_core equal_seven equal_wider);
my @tests=qw(fusion best consensus second agreement);
my @columns=qw(reports required methods mapped hits gains losses excluded);
sub hit {return 0+($_[0]>0 && $_[0]<=10)}
sub valid {
    my ($k,$x,$n)=@_;
    die "outside $k" if grep {$_!~/^\d+$/ || $_<1 || $_>$n} @$x{@bounds};
    die "nesting $k" unless $x->{core}>=$x->{seven} && $x->{seven}>=$x->{wider}
        && $x->{equal_core}>=$x->{equal_seven} && $x->{equal_seven}>=$x->{equal_wider};
    die "ties $k" if grep {$x->{$_}<$x->{'equal_'.$_}} qw(core seven wider);
}
print join(',',qw(wave group model),@columns),"\n";
for my $wave (qw(fourteenth fifteenth)) {
    my $src=$wave eq 'fourteenth'?'development':'cases';
    my $cases=index_by("$root/transfer/$src.csv",'issue');
    my $table=index_by("$root/limits/$wave-limits.csv",'issue');
    my $targets=index_by("$root/limits/$wave-targets.csv",qw(issue id));
    my (%items,%summary);
    for my $t (values %$targets) {
        die 'wave' unless $t->{wave} eq $wave;
        push @{$items{$t->{issue}}},$t;
    }
    for my $k (sort keys %$cases) {
        my $c=$cases->{$k};
        my $r=delete $table->{$k};
        my $t=delete($items{$k})//[];
        die "cohort $k" unless $r && $r->{wave} eq $wave && @$t==$c->{mapped};
        die "inputs $k" if grep {$r->{$_} ne $c->{$_}} qw(repo pool mapped outside unique fusion);
        die "union $k" unless $r->{best}==min(@$c{@arms});
        valid($k,$_,$c->{pool}) for @$t;
        for my $b (@bounds) {
            my $m=@$t ? min(map {$_->{$b}} @$t) : 0;
            die "$k $b minimum" unless $r->{$b}==$m;
        }
        for my $b (@tests) {
            die "ranking $k $b" unless $r->{$b}=~/^\d+$/ && $r->{$b}<=$c->{pool}
                && !!$r->{$b}==!!@$t;
        }
        die "impossible rank $k" if $r->{core}>$r->{fusion} || $r->{wider}>$r->{agreement}
            || $r->{seven}>min(@$r{qw(best consensus second)});
        for my $group ('all', 'repo/'.$c->{repo},grep {$c->{$_}} qw(outside unique)) {
            for my $name (@tests,@bounds) {
                my $o=$summary{$group}{$name}//={};
                ++$o->{reports};
                $o->{methods}+=$c->{pool};
                $o->{mapped}+=$c->{mapped};
                my ($base,$now)=(hit($r->{fusion}),hit($r->{$name}));
                $o->{hits}+=$now;
                $o->{gains}+=($now && !$base);
                $o->{losses}+=($base && !$now);
                $o->{excluded}+=!$now;
            }
        }
    }
    die "unpaired $wave" if keys %$table || keys %items;
    for my $group (sort keys %summary) {
        for my $name (@tests,@bounds) {
            my $o=$summary{$group}{$name};
            $o->{required}=int((4*$o->{reports}+4)/5);
            print join(',',$wave,$group,$name,@$o{@columns}),"\n";
        }
    }
}

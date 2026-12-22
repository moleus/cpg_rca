use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my $view=shift//'cases';
die 'cases or groups' unless $view eq 'cases' || $view eq 'groups';
my $labels=index_by('results/original-strict.csv','issue');
my $exits=index_by('results/first-exit.csv',qw(issue method_id mode));
my $cases=index_by('whole/results/full-roots/cases.csv','issue');
my $file='whole/results/alternatives/original-walks.tsv.gz';
my %walks;
for my $w (rows($file)) {
    my $k=$w->{issue};
    my $mode=$w->{mode};
    my $id="$k/$w->{method_id}/$mode";
    my $e=delete $exits->{$id} or die $id;
    die "$id group" unless $w->{strict}==$e->{strict} && $w->{strict}==exists($labels->{$k})
        && $w->{root}==($e->{status} eq 'direct_root');
    next unless $w->{strict};
    if (!$w->{root}) {
        die "$id ordinary" unless $w->{ordinary24}==$e->{steps} && ($w->{ordinary24}>0)==($e->{status} eq 'reached');
        die "$id check" if $e->{status} eq 'reached' && $e->{compatible}!=$w->{first_passes};
    }
    die "$id distance" if ($w->{walk}>0 && ($w->{ordinary}<1 || $w->{walk}<$w->{ordinary}))
        || $w->{walk24}!=($w->{walk}>24?-1:$w->{walk});
    push @{$walks{$k}{$mode}},[$w,$e];
}
die 'coverage' unless !keys(%$exits) && keys(%walks)==60 && keys(%$labels)==60;
my @flags=qw(prior roots ordinary24 first24 firstChanged walk24 walk values fieldFree fieldLocal
             instance static rescueFirst rescue24 rescueDeep rescueValues rescueAny union lost ordinaryDeep rejected);
my (@reports,%group);
for my $k (sort keys %walks) {
    my $r=$labels->{$k};
    my $c=$cases->{$k};
    my %b=map {$_=>0} @flags;
    $b{prior}=$r->{producers};
    die "$k labels" unless $r->{gold}==$c->{gold} && $r->{repo} eq $c->{repo};
    for my $mode (qw(values receiver)) {
        my $entries=$walks{$k}{$mode};
        die $k unless @$entries==$r->{gold};
        for my $pair (@$entries) {
            my ($w,$e)=@$pair;
            if ($w->{root}) {
                $b{roots}=1;
                next;
            }
            if ($mode eq 'values') {
                $b{values}=1 if $w->{walk}>0;
                next;
            }
            $b{ordinaryDeep}=1 if $w->{ordinary}>0;
            $b{walk}=1 if $w->{walk}>0;
            $b{walk24}=1 if $w->{walk24}>0;
            next unless $w->{ordinary24}>0;
            $b{ordinary24}=1;
            $b{first24}=1 if $w->{first_passes};
            $b{firstChanged}=1 if $w->{first_passes} && $e->{first_old};
            $b{instance}=1 if $e->{instance};
            $b{static}=1 if $e->{static};
            if (!$e->{instance} && !$e->{static} && !$e->{unbound}) {
                $b{fieldFree}=1;
                $b{fieldLocal}=1 if $e->{local} || $e->{parameter};
            }
        }
    }
    die "$k nesting" if $b{walk24}>$b{walk} || $b{first24}>$b{walk24} || $b{firstChanged}>$b{first24};
    $b{rescueFirst}=int(!$b{prior} && $b{first24});
    $b{rescue24}=int(!$b{prior} && $b{walk24});
    $b{rescueDeep}=int(!$b{prior} && $b{walk});
    $b{rescueValues}=int(!$b{prior} && $b{values});
    my $any=$b{walk} || $b{values} || $b{roots};
    $b{rescueAny}=int(!$b{prior} && $any);
    $b{union}=int($b{prior} || $any);
    $b{lost}=int($b{prior} && !$any);
    $b{rejected}=int(!$b{union} && $b{ordinaryDeep});
    push @reports,join(',',@$r{qw(issue repo mechanism gold)},@b{@flags});
    for my $g ('all',$r->{mechanism}) {
        ++$group{$g}{cases};
        $group{$g}{gold}+=$r->{gold};
        $group{$g}{$_}+=$b{$_} for @flags;
    }
}
if ($view eq 'cases') {
    print join(',',qw(issue repo mechanism gold),@flags),"\n",join("\n",@reports),"\n";
} else {
    print join(',',qw(mechanism n gold),@flags),"\n";
    for my $g(sort keys %group) {
        print join(',',$g,@{$group{$g}}{qw(cases gold),@flags}),"\n";
    }
}

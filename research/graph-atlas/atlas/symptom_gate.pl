use strict;
use warnings;
my %expected=(ninth=>[215,32],tenth=>[180,41],eleventh=>[313,45]);
my (%population,%seen,%count);
for my $wave (sort keys %expected) {
    open my $h,'<',"whole/results/$wave/eligibility.csv" or die $!;
    chomp(my $head=<$h>);
    my @cols=split /,/,$head;
    my ($total,$primary)=(0,0);
    while (<$h>) {
        chomp;
        my %r;
        @r{@cols}=split /,/,$_,-1;
        my ($k,$repo,$p,$rank)=@r{qw(issue repo primary initialized)};
        die $_ unless defined $k && length $repo && !exists $population{$k} && $p=~/^[01]$/ && $rank=~/^\d+$/;
        $total++;
        $primary+=$p;
        $population{$k}=[$repo,$wave,$p,($rank>0 && $rank<=10 ? 1:0)];
    }
    die $wave unless $total==$expected{$wave}[0] && $primary==$expected{$wave}[1];
}
open my $g,'<','results/project-symptoms.csv' or die $!;
chomp(my $header=<$g>);
my @rules=(split /,/,$header)[7..16];
die $header unless "@rules" eq 'comparison bad_frame decoding expired sql concurrent missing lifecycle retry parsing';
while (<$g>) {
    chomp;
    my ($k,$repo,$wave,$primary,undef,undef,undef,@m)=split /,/,$_,-1;
    die $k unless exists $population{$k} && !$seen{$k}++ && @m==@rules && !(grep { !/^[0-7]$/ } @m);
    my ($r,$w,$p,$hit)=@{$population{$k}};
    die $k unless $repo eq $r && $wave eq $w && $primary eq $p;
    next unless $p;
    my $any=0;
    $any|=$_ for @m;
    push @m,$any;
    for my $i (0..$#m) {
        for my $mask (1,3,7) {
            my $trigger=($m[$i]&$mask)?1:0;
            for my $group ($w,'pooled') {
                my $c=($count{$group}{$mask}{$i}//=[(0)x5]);
                $c->[0]++;
                $c->[1]+=$hit;
                $c->[2]+=$trigger;
                $c->[3]+=$trigger && !$hit;
                $c->[4]+=$trigger || $hit;
            }
        }
    }
}
die unless keys(%seen)==keys(%population);
push @rules,'union';
print "wave,mask,rule,cases,initialized,triggered,triggered_misses,optimistic_top10\n";
for my $group (qw(ninth tenth eleventh pooled)) {
    for my $mask (1,3,7) {
        for my $i (0..$#rules) {
            print join(',',$group,$mask,$rules[$i],@{$count{$group}{$mask}{$i}}),"\n";
        }
    }
}

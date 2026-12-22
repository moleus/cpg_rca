use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json);

my $pins=load_json('twentieth.json');
my $groups=index_by('results/reserve20.csv','prefix');
my $membership=index_by('results/twentieth-membership.csv','prefix');
my $links=index_by('results/twentieth-link.csv','prefix');
my (%owners,%claims,%pin,%root,%seen);
for my $e (rows('results/twentieth-roots.csv')) {
    my ($w,$p,$r,$h,$x)=@$e{qw(wave prefix repo pin root)};
    die "$w $p" unless $w=~/^[a-z]+$/ && $x=~/^[a-f0-9]{40}$/;
    my $ref=($pin{$w}//=load_json("$w.json"));
    die "$w $p" unless $ref->{$p}[0] eq $r && $ref->{$p}[1] eq $h && !$seen{$w}{$p}{$x}++;
    push @{$owners{$x}},"$w/$p";
    push @{$root{$p}},$x if $w eq 'twentieth';
}
for my $w (keys %pin) {
    die $w unless keys(%{$seen{$w}})==keys(%{$pin{$w}});
}
for my $e (rows('results/nineteenth-keys.csv'),rows('results/twentieth-keys.csv')) {
    for my $p (split / /,$e->{keys}) { die "alias $p" if $claims{$p}++ }
}
print "prefix,repo,scope,roots,shared,related_revisions,audited_separate,linked\n";
for my $p (sort keys %$pins) {
    my $r=$pins->{$p}[0];
    my $m=delete $membership->{$p};
    my $g=delete $groups->{$p};
    my $l=delete $links->{$p};
    die $p if grep {$_->{repo} ne $r} ($m,$g,$l);
    my @all=@{$root{$p}};
    my %shared=map {$_=>1} grep {$_ ne "twentieth/$p"} map {@{$owners{$_}}} @all;
    my $rev=0+!!($m->{earlier} || $m->{peer} || $m->{archive});
    my $ok=0+($g->{scope} eq 'separate' && !keys(%shared) && !$rev);
    print join(',',$p,$r,$g->{scope},scalar(@all),join(' ',sort keys %shared),$rev,$ok,$l->{production_change}),"\n";
}
die "extra" if keys(%$membership) || keys(%$groups) || keys(%$links);

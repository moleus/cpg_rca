use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json);

my $pins=load_json('twentyfirst.json');
my $groups=index_by('results/reserve21.csv','prefix');
my $membership=index_by('results/twentyfirst-membership.csv','prefix');
my $links=index_by('results/twentyfirst-link.csv','prefix');
my (%owners,%claims,%pin,%root,%seen,%identity);
for my $e (rows('results/twentyfirst-roots.csv')) {
    my ($w,$p,$r,$h,$x)=@$e{qw(wave prefix repo pin root)};
    die "$w $p" unless $w=~/^[a-z]+$/ && $x=~/^[a-f0-9]{40}$/;
    my $ref=($pin{$w}//=load_json("$w.json"));
    die "$w $p" unless $ref->{$p}[0] eq $r && $ref->{$p}[1] eq $h && !$seen{$w}{$p}{$x}++;
    push @{$owners{$x}},"$w/$p";
    push @{$root{$p}},$x if $w eq 'twentyfirst';
}
die 'missing roots' unless keys(%root)==keys(%$pins);
for my $w (keys %pin) {
    die $w unless keys(%{$seen{$w}})==keys(%{$pin{$w}});
    push @{$claims{$_}},"$w/$_" for keys %{$pin{$w}};
}
for my $w (qw(nineteenth twentieth twentyfirst)) {
    my $rows=index_by("results/$w-keys.csv",'prefix');
    die $w unless keys(%$rows)==keys(%{$pin{$w}});
    for my $p (keys %$rows) {
        my $e=$rows->{$p};
        my %keys=map {$_=>1} split / /,$e->{keys};
        die $p unless exists $pin{$w}{$p} && $keys{$p} && $e->{id}=~/^\d+$/;
        push @{$claims{$_}},"$w/$p" for keys %keys,"id/$e->{id}";
        $identity{$p}=[keys %keys,"id/$e->{id}"] if $w eq 'twentyfirst';
    }
}
print "prefix,repo,scope,roots,shared,aliases,related_revisions,audited_separate,non_commons,linked\n";
for my $p (sort keys %$pins) {
    my $r=$pins->{$p}[0];
    my $m=delete $membership->{$p};
    my $g=delete $groups->{$p};
    my $l=delete $links->{$p};
    die $p if grep {$_->{repo} ne $r} ($m,$g,$l);
    die $p unless $g->{status} eq 'pinned' && $g->{revision} eq $pins->{$p}[1];
    my @all=@{$root{$p}};
    my %shared=map {$_=>1} grep {$_ ne "twentyfirst/$p"} map {@{$owners{$_}}} @all;
    my %alias=map {$_=>1} grep {$_ ne "twentyfirst/$p"} map {@{$claims{$_}}} @{$identity{$p}};
    my $rev=0+!!($m->{earlier} || $m->{peer} || $m->{archive});
    my $ok=0+($g->{scope} eq 'separate' && !keys(%shared) && !keys(%alias) && !$rev);
    print join(',',$p,$r,$g->{scope},scalar(@all),join(' ',sort keys %shared),join(' ',sort keys %alias),
        $rev,$ok,0+($ok && $r!~/^commons-/),$l->{production_change}),"\n";
}
die "extra" if keys(%$membership) || keys(%$links) || grep {$_->{status} eq 'pinned'} values %$groups;

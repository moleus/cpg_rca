use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);

sub best {return @_ ? min(map {$_->{registered}} @_) : 0}
sub hit {return int($_[0]>0 && $_[0]<=10)}
sub depth {
    my @d=grep {$_>0} map {$_->{data}} @_;
    return @d?min(@d):-1;
}

my $cases=index_by('results/recent49.csv','issue');
my %edits;
for my $e (rows('results/panel-route-edits.csv')) {
    next unless $e->{difficult};
    die 'unknown case' if !$cases->{$e->{issue}};
    push @{$edits{$e->{issue}}},$e;
}
my $prior=index_by('results/twentyfirst-target-reports.csv','issue');
for my $e (rows('whole/results/twentyfirst/evaluation/edits.csv')) {
    my $k=$e->{issue};
    next unless $prior->{$k}{primary};
    die $k if !$cases->{$k} || $e->{role};
    push @{$edits{$k}},{%$e,data=>$e->{deep_receiver},calls=>$e->{deep_bothcall}};
}
die 'coverage' unless keys(%edits)==18 && keys(%$cases)==18;
my $methods=index_by('whole/results/roles57/methods.csv',qw(issue id));
my $fresh=index_by('results/roles57.csv',qw(issue id));
my %roles=map {$_=>index_by("results/$_-roles.csv",qw(issue id))} qw(seventeenth eighteenth nineteenth);
my %excluded=map {$_=>1} qw(GERONIMO-586 GUACAMOLE-944);
my (%binding,%eligible);
for my $panel (qw(twentieth twentyfirst)) {
    my $base="whole/results/binding50/$panel";
    %binding=(%binding,%{index_by("$base-edits.csv",qw(issue id))});
    %eligible=(%eligible,%{index_by("$base-reports.csv",'issue')});
}
my $origin=index_by('whole/results/origins51/edits.csv',qw(issue id));
my @header=qw(wave issue repo edits registered hit reached reviewed behavior rank behaviorHit dataDepth hasPath pathHit either calls interface origin combined);
print join(',',@header),"\n";
for my $k(sort keys %$cases) {
    my $r=$cases->{$k};
    my $w=$r->{wave};
    my @all=@{$edits{$k}};
    my %keys;
    for my $e (@all) {
        my $id="$k/$e->{id}";
        die $id unless !$keys{$id}++ && $e->{registered}>0 && ($e->{calls}==-1 || $e->{calls}>=3);
        if ($excluded{$k}) {
            $e->{judgment}='unassessed';
        } elsif ($roles{$w}) {
            my $a=$roles{$w}{$id} or die $id;
            $e->{judgment}=$a->{role};
            die $id unless $e->{role} eq 'ungraded' || $e->{role} eq $a->{role};
        } else {
            my $m=delete $methods->{$id} or die $id;
            my $a=delete $fresh->{$id} or die $id;
            die "$id method" unless $w eq $m->{wave} && $m->{method} eq $a->{method};
            $e->{judgment}=$a->{role};
        }
        die "$id role" unless $e->{judgment}=~/^(behavior|incidental|unrelated|format|support|unassessed)$/;
    }
    die "$k baseline" unless @all==$r->{edits} && best(@all)==$r->{rank} &&
        hit(best(@all))==$r->{hit} && (grep {$_->{data}>0} @all)==$r->{deep};
    my @behavior=grep {$_->{judgment} eq 'behavior'} @all;
    my $d=depth(@behavior);
    my $h=hit(best(@behavior));
    my $both=grep {hit($_->{registered}) && $_->{data}>0} @behavior;
    my @calls=grep {$_>0} map {$_->{calls}} @behavior;
    my ($i,$o)=(0,0);
    for my $e (@behavior) {
        my $id="$k/$e->{id}";
        if ($eligible{$k}) {
            my $b=$binding{$id} or die $id;
            die "$id rank" unless $b->{registered}==$e->{registered};
            $i=1 if $b->{interface_flag} && hit($b->{interface});
        }
        if (my $a=$origin->{$id}) {
            die "$id mismatch" unless $a->{registered}==$e->{registered} && $a->{role} eq 'behavior';
            $o=1 if $a->{selected} && hit($a->{group_size});
        }
    }
    print join(',', $w,$k,$r->{repo},scalar @all,best(@all),$r->{hit},int(depth(@all)>0),
        int(!$excluded{$k}),scalar @behavior,best(@behavior),$h,$d,int($d>0),int($both>0),int($h || $d>0),
        @calls?min(@calls):-1,$i,$o,int($h || $d>0 || $i || $o)),"\n";
}
die 'unused judgments' if keys %$methods || keys %$fresh;

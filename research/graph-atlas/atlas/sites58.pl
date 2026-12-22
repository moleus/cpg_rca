use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum0);

sub account {
    my ($g,$s)=@_;
    my $k=$g->{issue};
    die "$k visit" unless $g->{scannedSites}==sum0(@$g{qw(siteSource siteOther siteUncertain)}) &&
        $g->{sourceInvocations}==$g->{scannedSites}+$g->{unvisitedSites};
    return 'visited' unless $g->{unvisitedSites} || $s;
    die "$k remaining" unless $s && $g->{unvisitedSites}==1 && ($g->{detached}//-1)==0 && ($g->{stillAttached}//0)==1;
    die "$k mismatch" unless $g->{digest} eq $s->{graph} && $g->{parent} eq $s->{parent} &&
        $s->{issue} eq $k && $s->{before}==$g->{sourceInvocations} && $s->{scanned}==$g->{scannedSites} &&
        $s->{parsed}==$g->{parsed} && $s->{methods}==$g->{methods} && $s->{before}==$s->{retained};
    die "$k identity" unless $s->{file_sha256}=~/^[a-f0-9]{64}$/ &&
        $s->{start}>=0 && $s->{end}>$s->{start} && $s->{line}>0 && $s->{column}>0 &&
        !grep {$_!=1} @$s{qw(attached sameSite atStart sameSpan)};
    die "$k attribution" if grep {$_!=0} @$s{qw(entered differentIdentity owner coveringMethods direct role)};
    die "$k shape" unless $s->{path}=~m{/src/main/codegen/templates/[^/]+\.java$} &&
        $s->{directive} eq 'if' && $s->{predicate}=~/^starts(?:With|_with)$/ &&
        $s->{kind} eq 'METHOD_INVOCATION' && $s->{nearestEntered} eq 'ASSIGNMENT' && $s->{branch} eq 'lhs' &&
        $s->{ancestry}=~m{^METHOD_INVOCATION/GREATER_THAN/(?:CONDITIONAL_EXPRESSION/)?ASSIGNMENT/};
    return 'template';
}

sub run {
    my $sites=index_by('whole/results/arrow_sites/sites.csv','issue');
    my %related;
    for my $r (rows('whole/results/arrow_sites/relations.csv')) {
        my $k=$r->{issue};
        die "$k provenance" unless $sites->{$k} && !$r->{owner} && !$r->{sameFile} &&
            !$related{$k}{seen}{$r->{id}}++ && ($r->{direct} || $r->{role});
        $related{$k}{roots}++ if $r->{role};
        $related{$k}{edits}++ if $r->{direct};
    }
    my @cols=qw(parsed methods sourceInvocations scannedSites siteSource siteOther siteUncertain unvisitedSites);
    print join(',',qw(wave issue parent graph),@cols,qw(template remaining)),"\n";
    for my $wave (@_) {
        my $root="whole/results/$wave";
        my $graphs=index_by("$root/graphs.csv",qw(issue view));
        my $inputs=index_by("results/$wave-pairs.csv",'issue');
        if ($wave eq 'nineteenth') {
            for my $r (rows("results/$wave-legacy-pairs.csv")) {
                die 'duplicate alias' if $inputs->{$r->{issue}};
                $inputs->{$r->{issue}}=$r;
            }
        }
        die "$wave snapshots" unless keys(%$inputs) && keys(%$graphs)==2*keys(%$inputs);
        for my $k (sort keys %$inputs) {
            my $g=$graphs->{"$k/all"} or die $k;
            my $p=$graphs->{"$k/prior"} or die $k;
            die "$k input" if $g->{parent} ne $inputs->{$k}{parent} ||
                grep {$g->{$_} ne $p->{$_}} (@cols,qw(parent manifest digest));
            my $e=$wave eq 'nineteenth' ? delete $sites->{$k} : undef;
            if ($e) {
                die "$k anchors" unless $g->{logs}==$e->{logCalls} && $g->{frameCalls}==$e->{frameCalls} &&
                    $e->{rootMethods}==($related{$k}{roots}//0) && $e->{edits}==$related{$k}{edits};
            }
            my $n=int(account($g,$e) eq 'template');
            die "$k projection" if account($p,$e) ne ($n?'template':'visited');
            print join(',',$wave,$k,@$g{qw(parent digest)},@$g{@cols},$n,$g->{unvisitedSites}-$n),"\n";
        }
    }
    die 'orphan evidence' if keys %$sites;
}
run(qw(nineteenth twentieth twentyfirst),@ARGV) unless caller;
1;

package Cohort;
use strict;
use warnings FATAL => 'all';
use AtlasTables qw(index_by);
use ApacheFields qw(load_json);

sub size {
    my ($wave,$manifest,$dir)=@_;
    my $pins=load_json($manifest);
    my $pages=index_by("$dir/$wave-cohort.csv",'prefix');
    my $links=index_by("$dir/$wave-link.csv",'prefix');
    my $pairs=index_by("$dir/$wave-pairs.csv",'issue');
    my (%counts,%commits,%repos);
    for my $p (keys %$pins) {
        my ($repo,$sha)=@{$pins->{$p}};
        die "$p pin" if $repos{$repo}++ || $sha!~/^[a-f0-9]{40}$/;
        my $c=delete $pages->{$p} or die "$p pages";
        my $s=delete $links->{$p} or die "$p link";
        die "$p identity" unless $s->{repo} eq $repo && $c->{issues} eq $s->{issues}
            && $c->{pages}=~/^[1-9]\d*$/ && $c->{fields_sha256}=~/^[a-f0-9]{64}$/;
        my $n;
        for my $step (qw(issues with_logs unique_link_with_logs chronological production_change)) {
            my $next=$s->{$step};
            die "$p $step" unless $next=~/^\d+$/ && (!defined($n) || $next<=$n);
            $n=$next;
        }
        $counts{$p}=$n;
    }
    die "$wave extra projects" if keys(%$pages) || keys(%$links);
    for my $k (keys %$pairs) {
        my ($p)=$k=~/^([A-Z][A-Z0-9]+)-\d+$/;
        my $r=$pairs->{$k};
        die "$k pair" unless defined($p) && $counts{$p} && $pins->{$p}[0] eq $r->{repo}
            && $r->{links} eq '1' && $r->{strict} eq '1' && $r->{logs}=~/^[1-9]\d*$/
            && $r->{files}=~/^[1-9]\d*$/ && $r->{fields_sha256}=~/^[a-f0-9]{64}$/
            && $r->{fix}=~/^[a-f0-9]{40}$/ && $r->{parent}=~/^[a-f0-9]{40}$/
            && $r->{parent} ne $r->{fix} && !$commits{$r->{fix}}++;
        --$counts{$p};
    }
    die "$wave missing pairs" if grep {$_} values %counts;
    return scalar keys %$pairs;
}

1;

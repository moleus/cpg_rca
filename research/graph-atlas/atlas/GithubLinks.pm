package GithubLinks;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
our @EXPORT_OK=qw(close_refs history);

sub close_refs {
    my ($message,$repo,$alias)=@_;
    my %ids;
    my $multiple=0;
    $message=~s/^[ \t]*(\x60{3,}|~{3,}).*?(?:\n[ \t]*\1[ \t]*$|\z)/\n/msg;
    $message=~s/^[ \t]*>.*?$//mg;
    $message=~s/\x60[^\x60\n]*\x60//g;
    my $target=qr{(?:(?:https://github\.com/)?([a-z0-9._-]+/[a-z0-9._-]+)(?:/issues/|\#)|\#)([1-9]\d*)(?![\w/])}i;
    while ($message=~m{(?<![\w/-])(?:fix(?:es|ed)?|clos(?:e|es|ed)|resolv(?:e|es|ed))\b[ \t]*:?[ \t]+$target}ig) {
        my ($owner,$n)=($1,$2);
        if (!defined($owner) || lc($owner) eq "apache/$repo" || lc($owner) eq "apache/$alias") {
            $ids{$n}=1;
        } else {
            $multiple=1;
        }
        my $rest=substr($message,pos($message));
        while ($rest=~s{^[ \t]*(?:(?:,|&|\band\b)\s*)?$target}{}i) {
            my ($project,$num)=($1,$2);
            $multiple=1;
            $ids{$num}=1 if !defined($project) || lc($project) eq "apache/$repo" || lc($project) eq "apache/$alias";
        }
    }
    return [sort {$a<=>$b} keys %ids],$multiple;
}

sub history {
    my ($fh,$repo,$alias,$pin)=@_;
    local $/="\0";
    my (%commits,%links,%stats);
    my @counts=qw(commits single mentions ambiguous excluded unique repeated);
    @stats{@counts}=(0)x@counts;
    while (defined(my $row=<$fh>)) {
        die 'incomplete commit' unless chomp $row;
        my ($fix,$parents,$time,$message)=split /\t/,$row,4;
        die 'commit' unless defined($message) && $fix=~/^[0-9a-f]{40}$/ && !$commits{$fix}++ &&
            $parents=~/^(?:[0-9a-f]{40}(?: [0-9a-f]{40})*)?$/ && $time=~/^\d+$/;
        $stats{commits}++;
        next unless length($parents)==40;
        $stats{single}++;
        my ($keys,$extra)=close_refs($message,$repo,$alias);
        next unless @$keys;
        $stats{mentions}++;
        my $ambiguous=@$keys>1 || $extra;
        my $excluded=$message=~/\b(?:revert(?:ed|s|ing)?|backport(?:ed|s|ing)?|cherry[ -]pick(?:ed|s|ing)?|security|vulnerabilit(?:y|ies)|CVE-\d+)\b/i;
        $stats{ambiguous}++ if $ambiguous;
        $stats{excluded}++ if $excluded && !$ambiguous;
        for my $n (@$keys) {
            push @{$links{$n}},($excluded || $ambiguous)?undef:[$parents,$fix,$time];
        }
    }
    die 'pin missing' unless $commits{$pin};
    my %selected;
    for my $n (keys %links) {
        my $v=$links{$n};
        if (@$v!=1) {$stats{repeated}++; next}
        next if !$v->[0];
        $selected{$n}=$v->[0];
        $stats{unique}++;
    }
    return \%selected,\%stats;
}
1;

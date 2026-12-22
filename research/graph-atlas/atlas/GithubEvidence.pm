package GithubEvidence;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
use ApacheFields qw(stamp log_lines);
our @EXPORT_OK=qw(check_issue);

sub when {
    my ($s)=@_;
    return unless defined $s && $s=~/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z\z/;
    $s=~s/Z\z/+0000/;
    return scalar eval {stamp($s)};
}
sub check_issue {
    my ($link,$r,$events,$version,$complete)=@_;
    my ($k,$repo,$fix,$time)=@$link{qw(issue repo fix committed)};
    die 'link' unless $repo=~/^[a-z0-9-]+$/ && $fix=~/^[a-f0-9]{40}$/
        && $time=~/^[1-9]\d*$/ && $k=~/^GH[A-Z0-9]+-([1-9]\d*)$/;
    my $num=$1;
    return 'unavailable' unless ref($r) eq 'HASH';
    return 'identity' unless ($r->{number}//'') eq $num && lc($r->{url}//'') eq
        "https://api.github.com/repos/apache/$repo/issues/$num";
    return 'pull' if exists $r->{pull_request};
    return 'not_completed' unless ($r->{state}//'') eq 'closed' && ($r->{state_reason}//'') eq 'completed';
    return 'metadata' unless ref($r->{labels}) eq 'ARRAY' && defined $r->{title};
    my @labels=map {ref($_) eq 'HASH' ? ($_->{name}//'') : $_} @{$r->{labels}};
    my $body=$r->{body}//'';
    return 'excluded' if join("\n",$r->{title},$body,@labels)=~
        /\b(?:security|vulnerabilit(?:y|ies)|CVE-\d+|GHSA-|exploit|privilege escalation|remote code execution)\b/i;
    my $type=ref($r->{type}) eq 'HASH' ? $r->{type}{name} : undef;
    return 'not_bug' unless lc($type//'') eq 'bug' ||
        grep { /^(?:(?:kind|type)\s*[:\/-]\s*)?bug\z/i } @labels;
    my @logs=log_lines($body);
    return 'no_log' unless @logs;
    my $created=when($r->{created_at});
    my $closed=when($r->{closed_at});
    return 'dates_unknown' unless defined $created && defined $closed;
    return 'chronology' unless $created<$time && $time<=$closed;
    return 'events_missing' unless $complete && ref($events) eq 'ARRAY';
    my @closures;
    for my $e (@$events) {
        return 'event_unknown' unless ref($e) eq 'HASH' && defined $e->{event};
        return 'reopened' if $e->{event} eq 'reopened';
        push @closures,$e if $e->{event} eq 'closed';
        next unless $e->{event} eq 'renamed';
        my $at=when($e->{created_at});
        return 'dates_unknown' unless defined $at;
        return 'renamed' unless $created<=$at && $at<$time;
    }
    return 'closure_missing' unless @closures==1;
    my $c=$closures[0];
    return 'closure_other' unless ($c->{commit_id}//'') eq $fix;
    my $at=when($c->{created_at});
    return 'dates_unknown' unless defined $at;
    return 'closure_time' unless $at==$closed;
    return 'revision_unknown' unless ref($version) eq 'HASH' && exists $version->{lastEditedAt};
    return 'revision_mismatch' unless defined($r->{node_id}) && ($version->{id}//'') eq $r->{node_id}
        && defined($version->{title}) && $r->{title} eq $version->{title}
        && defined($version->{body}) && $body eq $version->{body};
    if (defined $version->{lastEditedAt}) {
        my $edited=when($version->{lastEditedAt});
        return 'dates_unknown' unless defined $edited;
        return 'edited' unless $created<=$edited && $edited<$time;
    }
    return 'candidate';
}
1;

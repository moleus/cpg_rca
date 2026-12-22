package GithubVersion68;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
use GithubEvidence qw(check_issue);
use Digest::SHA qw(sha256_hex);
use JSON::PP;
our @EXPORT_OK=qw(batch first_pass details fingerprint);
my $json=JSON::PP->new->canonical->utf8;

sub fingerprint {return sha256_hex($json->encode($_[0]))}

sub batch {
    my ($repo,$full,@numbers)=@_;
    die 'repository' unless $repo=~/^[a-z0-9-]+$/;
    my %seen;
    die 'batch size' unless @numbers && @numbers<=50;
    die 'numbers' if grep {$_!~/^[1-9]\d*$/ || $seen{$_}++} @numbers;
    my $info='id number state stateReason issueType{name} labels(first:20){nodes{name}pageInfo{hasNextPage}} lastEditedAt';
    $info.=' title body createdAt closedAt' if $full;
    my @parts=map {"n$_:issueOrPullRequest(number:$_){__typename ... on Issue{$info} ... on PullRequest{number}}"} @numbers;
    return 'query{rateLimit{remaining} repository(owner:"apache",name:"'.$repo.'"){databaseId '.join(' ',@parts).'}}';
}

sub first_pass {
    my ($v,$n)=@_;
    return 'missing' unless ref($v) eq 'HASH' && ($v->{number}//0)==$n;
    return 'pull' if ($v->{__typename}//'') eq 'PullRequest';
    return 'unknown' unless ($v->{__typename}//'') eq 'Issue' && defined($v->{state}) && defined($v->{id});
    return 'not_completed' unless $v->{state} eq 'CLOSED';
    return 'verify' unless defined($v->{stateReason});
    return 'not_completed' unless $v->{stateReason} eq 'COMPLETED';
    my $l=$v->{labels};
    return 'verify' unless exists $v->{issueType} && ref($l) eq 'HASH' && ref($l->{nodes}) eq 'ARRAY'
        && defined $l->{pageInfo}{hasNextPage} && !$l->{pageInfo}{hasNextPage};
    return 'verify' if defined $v->{issueType} && lc($v->{issueType}{name}//'') eq 'bug';
    return 'verify' if grep {!defined($_->{name}) || $_->{name}=~/^(?:(?:kind|type)\s*[:\/-]\s*)?bug\z/i} @{$l->{nodes}};
    return 'not_bug';
}

sub details {
    my ($link,$v)=@_;
    my ($n)=$link->{issue}=~/-(\d+)$/;
    return 'changed' unless first_pass($v,$n) eq 'verify';
    return 'rest' if $v->{labels}{pageInfo}{hasNextPage} || !defined $v->{stateReason};
    return 'rest' unless defined($v->{body}) && defined($v->{title}) && defined($v->{createdAt}) && defined($v->{closedAt});
    my $r={number=>$n,url=>"https://api.github.com/repos/apache/$link->{repo}/issues/$n",node_id=>$v->{id},
        title=>$v->{title},body=>$v->{body},state=>'closed',state_reason=>'completed',type=>$v->{issueType},
        labels=>$v->{labels}{nodes},created_at=>$v->{createdAt},closed_at=>$v->{closedAt}};
    my $p=check_issue($link,$r,undef,undef,0);
    return $p eq 'events_missing' ? 'rest' : $p;
}

1;

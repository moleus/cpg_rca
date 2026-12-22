package GithubProjection69;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
use Digest::SHA qw(sha256_hex);
use Encode qw(encode_utf8);
use ApacheFields qw(log_lines digest stamp production);
use GithubVersion68 qw(fingerprint);
use GithubEvidence ();
our @EXPORT_OK=qw(projection sources);

sub projection {
    my ($link,$proof,$r)=@_;
    my $k=$proof->{issue};
    die 'link' unless $link->{issue} eq $k && $k=~/^GH[A-Z0-9]+-([1-9]\d*)$/;
    my $n=$1;
    die 'identity' unless $r->{number}==$n && lc($r->{url}) eq
        "https://api.github.com/repos/apache/$link->{repo}/issues/$n" && !exists $r->{pull_request};
    die 'state' unless ($r->{state}//'') eq 'closed' && ($r->{state_reason}//'') eq 'completed';
    die 'text' unless defined($r->{title}) && defined($r->{body})
        && fingerprint([@$r{qw(title body)}]) eq $proof->{text};
    my $created=GithubEvidence::when($r->{created_at});
    my $closed=GithubEvidence::when($r->{closed_at});
    die 'time' unless defined($created) && defined($closed) && $created<$link->{committed} && $link->{committed}<=$closed;
    if ($proof->{edited} ne 'null') {
        my $at=GithubEvidence::when($proof->{edited});
        die 'edit' unless defined($at) && $created<=$at && $at<$link->{committed};
    }
    my $fields={summary=>$r->{title},description=>$r->{body},created=>$r->{created_at}};
    my @lines=log_lines($fields->{description});
    die 'logs' unless @lines;
    my $raw=join "\n",@lines;
    my $words=join ' ',lc($raw)=~/[a-z]{3,}/g;
    my $audit={fields_sha256=>digest($fields),logs=>scalar(@lines),raw_sha256=>sha256_hex(encode_utf8($raw)),
        words_sha256=>length($words) ? sha256_hex(encode_utf8($words)) : ''};
    return ({key=>$k,fields=>$fields},$audit);
}

sub sources {
    my ($raw)=@_;
    my @parts=split /\0/,$raw,-1;
    die 'unterminated' if length($raw) && pop(@parts) ne '';
    my (%paths,%before,%after);
    while (@parts) {
        my ($meta,$path)=splice @parts,0,2;
        die 'raw diff' unless defined $path && length($path) && !$paths{$path}++
            && $meta=~/^:(\d{6}) (\d{6}) ([0-9a-f]{40}) ([0-9a-f]{40}) M$/;
        my ($prev,$next,$a,$b)=($1,$2,$3,$4);
        next unless production($path,'twentythird');
        die 'mode' unless $prev=~/^100(?:644|755)$/ && $next=~/^100(?:644|755)$/;
        push @{$before{$a}},$path;
        push @{$after{$b}},$path;
    }
    my @paths=sort map {@$_} values %before;
    return {files=>scalar(@paths),before=>[sort keys %before],after=>[sort keys %after],
        source_sha256=>join(' ',sort map {sha256_hex($_)} keys %before)};
}

1;

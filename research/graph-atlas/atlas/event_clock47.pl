use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(log_lines digest);
use LogEvidence qw(evidence opaque);
use JSON::PP;

sub paired {
    my (%seen,%groups,%ambiguous);
    for my $l (@_) {
        next if $seen{$l}++;
        my %ids;
        while ($l=~/(?<![\w.-])((?:trace|span|request|invocation|correlation)[_ -]?id|traceparent)["']?\s*[:=]\s*["']?([a-z0-9][a-z0-9_.:-]{4,})(?=[\s"',;\]\)}]|$)/ig) {
            my ($k,$v)=(lc($1),$2);
            $k=~s/[_ -]//g;
            next if $v=~/^(?:unknown|undefined|false|default|empty|missing|0+|none|null|unset|redacted|[x*]+)$/i;
            if ($k eq 'traceparent') {
                next unless $v=~/^00-([a-f0-9]{32})-([a-f0-9]{16})-[a-f0-9]{2}$/i;
                my ($trace,$parent)=($1,$2);
                next if $parent=~/^0+$/ || $trace=~/^0+$/;
                ($k,$v)=('traceid',lc $trace);
            }
            $v=lc $v if $k=~/^(?:spanid|traceid)$/ && $v=~/^[0-9a-f]{16}(?:[0-9a-f]{16})?$/i;
            $ids{$k}{$v}=1;
        }
        next unless keys %ids;
        if (grep {keys(%$_)>1} values %ids) {
            $ambiguous{$l}=1;
            next;
        }
        my %keys=map {$_=>(keys %{$ids{$_}})[0]} keys %ids;
        my $instant=LogEvidence::instant($l);
        my @group;
        for my $k (qw(traceid requestid correlationid invocationid)) {
            push @group,[$k,$keys{$k}] if exists $keys{$k};
        }
        push @group,['span',$keys{traceid},$keys{spanid}] if exists $keys{traceid} && exists $keys{spanid};
        for my $id (@group) {
            my $x=$groups{$id->[0]}{join "\t",@$id}||={lines=>0,times=>{}};
            $x->{lines}++;
            $x->{times}{$instant}=1 if length($instant//'');
        }
    }
    my @out=(scalar keys %ambiguous);
    for my $k (qw(traceid requestid correlationid invocationid span)) {
        my @g=values %{$groups{$k}||{}};
        push @out,scalar(grep {$_->{lines}>1} @g),scalar(grep {keys(%{$_->{times}})>1} @g);
    }
    return @out;
}

sub audit {
    my $w=shift or die 'expected archive path';
    my %groups;
    for my $r(rows("results/service-contracts.csv")) {
        $groups{$r->{wave}}{$r->{issue}}=$r;
    }
    print join(',',qw(wave issue repo lines distinct levels dated zoned thread named timed mentioned bracket
        uuid several single unique shared braces dates times repeated ambiguous trace traceTime request
        requestTime correlation correlationTime invocation invocationTime span spanTime finished)),"\n";
    for my $wave (sort keys %groups) {
        my $pins=index_by("results/$wave-pairs.csv","issue");
        my $want=$groups{$wave};
        my @pages=sort glob "$w/$wave/jira/*/*.json";
        die $wave unless @pages;
        my $keep=encode_json({map {$_=>1} keys %$want});
        open my $h,'-|','jq','-c','--argjson','keep',$keep,'.issues[]|select($keep[.key])|[.key,.fields]',@pages or die $!;
        my %out;
        while (<$h>) {
            my ($k,$f)=@{decode_json($_)};
            my $r=delete $want->{$k};
            my $p=$pins->{$k};
            die "$k pin" unless $p && $r && $r->{repo} eq $p->{repo} && $r->{parent} eq $p->{parent}
                && digest($f) eq $p->{fields_sha256};
            my @lines=log_lines($f->{description});
            die "$k count" unless @lines==$p->{logs};
            my %unique=map {$_=>1} @lines;
            my $ends=grep {/\bFinished at:\s+\d/ && length(LogEvidence::instant($_)//'')} keys %unique;
            $out{$k}=join(',',$wave,$k,$r->{repo},evidence(@lines),opaque(@lines),paired(@lines),$ends);
        }
        close $h or die $!;
        die "$wave missing" if keys %$want;
        print "$out{$_}\n" for sort keys %out;
    }
}

audit(@ARGV) unless caller;
1;

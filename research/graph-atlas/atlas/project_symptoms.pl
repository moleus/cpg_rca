use strict;
use warnings;
use JSON::PP;
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(digest);
use ReportChannels qw(observations);
my $cache=shift or die "expected cache";
my (%seen,%cases,%take,%primary);
my @rules=(
    [comparison=>qr/comparison method violates its general contract|\bTimSort\b/i],
    [bad_frame=>qr/\b(?:unsupported|unexpected|invalid|unknown|illegal|unrecognized)\s+(?:frame|packet|message)\s+(?:type|kind|code)\b/i],
    [decoding=>qr/(?:decod(?:er|ing)|deserializ(?:er|ation)|unmarshal)/i],
    [expired=>qr/(?:expir(?:ed|ation|y)|time.?to.?live)/i],
    [sql=>qr/(?:SQLState|SQLException|sqlstate|(?:lock|transaction)\s+(?:timeout|aborted))/i],
    [concurrent=>qr/\bConcurrentModificationException\b/],
    [missing=>qr/\bNullPointerException\b/],
    [lifecycle=>qr/\b(?:closed|shutdown|terminating|closing|startup|stopped|started|starting)\b/i],
    [retry=>qr/\b(?:failover|reconnect\w*|retry\w*|timed out|time[- ]?out)\b/i],
    [parsing=>qr/\b(?:NumberFormatException|ParseException|ClassCastException|MalformedURLException|UnsupportedEncodingException|URISyntaxException)\b/],
);
for my $wave (qw(ninth tenth eleventh)) {
    open my $h,'<',"whole/results/$wave/eligibility.csv" or die $!;
    chomp(my $head=<$h>);
    my @c=split /,/,$head;
    while (<$h>) {
        chomp;
        my %r;
        @r{@c}=split /,/,$_,-1;
        die if exists $primary{$r{issue}};
        $primary{$r{issue}}=$r{primary};
    }
    open my $p,'<',"results/$wave-pairs.csv" or die $!;
    <$p>;
    while (<$p>) {
        my ($k,$repo,$sha,undef,undef,$n)=split /,/;
        die $k unless !exists $cases{$k} && defined $primary{$k} && $k=~/^([A-Z0-9]+)-\d+$/;
        $take{"$wave/jira/$1"}{$k}=1;
        $cases{$k}=[$repo,$wave,$sha,$n];
    }
}
die unless keys(%cases)==708 && keys(%primary)==708;
print join(',',qw(issue repo wave primary logs exceptions frames),map { $_->[0] } @rules),"\n";
for my $dir (sort keys %take) {
    my $ids=encode_json($take{$dir});
    my @files=sort glob "$cache/$dir/*.json";
    die $dir unless @files;
    open my $f,'-|','jq','-c','--argjson','ids',$ids,'.issues[] | select($ids[.key]) | [.key,.fields]',@files or die $!;
    while (<$f>) {
        my ($k,$r)=@{decode_json($_)};
        my ($repo,$wave,$sha,$n)=@{$cases{$k}};
        die $k if $seen{$k}++ || digest($r) ne $sha;
        my @e=observations($r->{description});
        die $k unless @{$e[0]}==$n;
        my @mask;
        for my $rule (@rules) {
            my $flags=0;
            for my $j (0..2) {
                $flags|=1<<$j if grep { /$rule->[1]/ } @{$e[$j]};
            }
            push @mask,$flags;
        }
        print join(',',$k,$repo,$wave,$primary{$k},(map {scalar @$_} @e),@mask),"\n";
    }
    close $f or die $dir;
}
die unless keys(%seen)==keys(%cases);

use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ReportChannels qw(observations);
use ApacheFields qw(digest);
use JSON::PP;

my $w=shift or die 'expected archive path';
my %groups;
my @data=rows('results/activation49.csv');
die 'population' unless @data==626;
for my $r (@data) {
    next unless $r->{rules}=~/\btype\b/;
    die $r->{issue} if $groups{$r->{wave}}{$r->{issue}};
    $groups{$r->{wave}}{$r->{issue}}=$r;
}
print "wave,issue,logs,headers,serialization,thread_pool\n";
for my $v (sort keys %groups) {
    my $set=$groups{$v};
    my $pins=index_by("results/$v-pairs.csv","issue");
    my @pages=sort glob "$w/$v/jira/*/*.json";
    die $v unless @pages;
    my $keep=encode_json({map {$_=>1} keys %$set});
    open my $h,'-|','jq','-c','--argjson','keep',$keep,'.issues[]|select($keep[.key])|[.key,.fields]',@pages or die $!;
    my %data;
    while (<$h>) {
        my ($k,$fields)=@{decode_json($_)};
        my $r=delete $set->{$k};
        die "$k inputs" unless $r && digest($fields) eq $pins->{$k}{fields_sha256};
        my ($logs,$heads,$frames)=observations($fields->{description});
        my @main=grep {!/^\s*Suppressed:/} @$heads;
        die "$k size" unless @$logs==$r->{logs} && @main==$r->{headers} && @$frames==$r->{frames};
        my @err=grep {/\bNotSerializableException\b/ia} @$logs,@main;
        my @pools=grep {/\bNotSerializableException:\s+java\.util\.concurrent\.ThreadPoolExecutor\b/} @err;
        $data{$k}=join(',',@$r{qw(wave issue logs headers)},scalar @err,scalar @pools);
    }
    close $h or die $!;
    die $v if keys %$set;
    print "$data{$_}\n" for sort keys %data;
}

use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ReportChannels qw(observations);
use ApacheFields qw(digest load_json);
use JSON::PP;
my ($w,$file)=@ARGV;
my $rules=load_json($file);
my @keys=sort keys %$rules;
my %groups;
for my $r (rows("results/writer-opportunities.csv")) {
    $groups{$r->{wave}}{$r->{issue}}=1;
}
print join(',',qw(wave issue logs headers frames),@keys),"\n";
for my $wave (sort keys %groups) {
    my $pairs=index_by("results/$wave-pairs.csv","issue");
    my $targets=$groups{$wave};
    my @pages=sort glob "$w/$wave/jira/*/*.json";
    die $wave unless @pages;
    open my $h,'-|','jq','-c','--argjson','keep',encode_json($targets),'.issues[]|select($keep[.key])|[.key,.fields]',@pages or die $!;
    my %rows;
    while (<$h>) {
        my ($k,$fields)=@{decode_json($_)};
        die $k unless delete($targets->{$k}) && digest($fields) eq $pairs->{$k}{fields_sha256};
        my ($logs,$heads,$frames)=observations($fields->{description});
        die $k unless @$logs==$pairs->{$k}{logs};
        my @main=grep {!/^\s*Suppressed:/} @$heads;
        my $q=join "\n",@$logs,@main;
        $rows{$k}=join(',', $wave,$k,scalar @$logs,scalar @main,scalar @$frames,
            map { $q=~/$rules->{$_}/ia ? 1 : 0 } @keys);
    }
    close $h or die $!;
    die $wave if keys %$targets;
    print "$rows{$_}\n" for sort keys %rows;
}

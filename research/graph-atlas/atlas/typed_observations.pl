use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use TypedContinuation qw(diagnostics);
use JSON::PP;
use Digest::SHA qw(sha256_hex);
use Encode qw(encode_utf8);
use Time::HiRes qw(sleep);

my $root=shift or die 'expected intake root';
my (%want,%expected,%seen,%skip);
$skip{'QPID-8477'}=1;
$skip{$_->{issue}}=1 for grep {$_->{label} eq 'unassessed'} rows('results/failed-cases.csv');
for my $file ('wrapped',map {"wrapped-$_"} qw(thirteenth fourteenth fifteenth sixteenth)) {
    for my $r (rows("results/$file.csv")) {
        my ($q,$w)=@$r{qw(issue wave)};
        next if !$r->{primary} || $skip{$q};
        my ($prefix)=split /-/,$q;
        $want{$w}{$w eq 'original' ? '.' : $prefix}{$q}=1;
        die $q if $expected{$q};
        $expected{$q}=$r->{desc_sha256};
    }
}
die 'group' unless keys(%expected)==288;
print "wave,issue,messages,casts,unique_casts\n";
for my $w (sort keys %want) {
    for my $prefix (sort keys %{$want{$w}}) {
        my @pages=$w eq 'original' ? glob("$root/jira-all-*.json") : glob("$root/$w/jira/$prefix/*.json");
        die $prefix unless @pages;
        open my $h,'-|','jq','-c','--argjson','ids',encode_json($want{$w}{$prefix}),
            '.issues[] | select($ids[.key]) | [.key,.fields.description]',@pages or die $!;
        while (<$h>) {
            my ($q,$text)=@{decode_json($_)};
            $text//='';
            die $q if $seen{$q}++ || sha256_hex(encode_utf8($text)) ne $expected{$q};
            my $events=diagnostics($text);
            my @casts=grep {length} map {$_->{transfer}} @$events;
            my %types=map {$_=>1} @casts;
            print join(',',$w,$q,scalar(@$events),scalar(@casts),scalar(keys %types)),"\n";
        }
        close $h or die $prefix;
        sleep 0.1;
    }
}
die 'missing' if keys(%seen)!=keys(%expected);

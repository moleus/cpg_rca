use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ExceptionHeaders qw(headers);
use ApacheFields qw(digest);
use JSON::PP qw(decode_json encode_json);
use Time::HiRes qw(sleep);
use Encode qw(encode_utf8);
use Digest::SHA qw(sha256_hex);

my ($root)=@ARGV;
die "expected cache" unless @ARGV==1;
my (%hash,%seen);
for my $file (qw(wrapped wrapped-thirteenth wrapped-fourteenth)) {
    for my $r (rows("results/$file.csv")) {
        die "duplicate $r->{issue}" if exists $hash{$r->{issue}};
        $hash{$r->{issue}}=$r->{desc_sha256};
    }
}
my @out;
for my $w (qw(original ninth tenth eleventh twelfth thirteenth fourteenth)) {
    my $pairs=index_by("results/$w-pairs.csv",'issue');
    my %wanted;
    for my $q (keys %$pairs) {
        my ($prefix)=split /-/,$q;
        $wanted{$w eq "original" ? "." : $prefix}{$q}=1;
    }
    for my $prefix (sort keys %wanted) {
        my @pages=$w eq 'original' ? glob("$root/jira-all-*.json") : glob("$root/$w/jira/$prefix/*.json");
        for my $page (@pages) {
            open my $in,'-|','jq','-c','--argjson','ids',encode_json($wanted{$prefix}),
                '.issues[] | select($ids[.key]) | [.key,.fields]', $page or die $!;
            while (<$in>) {
                my ($q,$fields)=@{decode_json($_)};
                die "duplicate $q" if $seen{$q}++;
                die "digest $q" if $w ne "original" && digest($fields) ne $pairs->{$q}{fields_sha256};
                my $text=$fields->{description} // '';
                die "text $q" unless delete($hash{$q}) eq sha256_hex(encode_utf8($text));
                my @h=headers($text);
                push @out, map { "$w,$q,$_" } (@h ? @h : (',,,0'));
            }
            close $in or die $page;
            sleep 0.1;
        }
    }
    die "missing $w" if grep { !$seen{$_} } keys %$pairs;
}
die 'coverage' if keys %hash || keys(%seen)!=1714;
print "wave,issue,type,role,message_sha256,count\n",map { "$_\n" } sort @out;

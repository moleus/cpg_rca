use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(load_json digest);
use Digest::SHA;
use File::Path qw(make_path);
use Time::HiRes qw(sleep);
$|=1;
my ($dir,@prefixes)=@ARGV;
die "expected cache and projects" unless @prefixes;
for my $p (@prefixes) {
    die $p unless $p =~ /^[A-Z][A-Z0-9]+$/;
    my $sub="$dir/jira/$p";
    make_path($sub);
    my ($start,$count,%seen,%pages)=(0);
    my $fingerprint=Digest::SHA->new(256);
    while (!defined($count) || $start<$count) {
        my $file=sprintf('%s/%05d.json',$sub,$start);
        my $new=!-f $file;
        my $input=$new ? "$file.part" : $file;
        if ($new) {
            system('curl','-fsSL','--max-time','90','--retry','4','--get',
                '--data-urlencode',"jql=project = $p AND issuetype = Bug AND resolution = Fixed ORDER BY key DESC",
                '--data-urlencode','maxResults=500','--data-urlencode','fields=summary,description,created,resolutiondate',
                '--data-urlencode',"startAt=$start",'https://issues.apache.org/jira/rest/api/2/search','-o',$input)==0 or die $p;
            sleep 1;
        }
        my $page=load_json($input);
        $count//=$page->{total};
        die "offset $file" if $page->{total}!=$count || $page->{startAt}!=$start;
        my @rows=@{$page->{issues}};
        die "length $file" if (!@rows && $count) || @rows+$start>$count;
        for my $r (@rows) {
            die "issue $file" if $r->{key}!~/^\Q$p\E-\d+$/ || $seen{$r->{key}}++;
            die "fields $file" if grep { !exists $r->{fields}{$_} } qw(summary description created resolutiondate);
            $fingerprint->add($r->{key},' ',digest($r->{fields}),"\n");
        }
        if ($new) { rename $input,$file or die "$file $!" }
        $pages{$file}=1;
        $start+=@rows;
    }
    die "extra $p" if grep { !$pages{$_} } glob("$sub/*.json");
    die "count $p" unless $count==keys %seen;
    print join(',', $p, $count, scalar(keys %pages), $fingerprint->hexdigest), "\n";
}

use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use GithubVersion68 qw(fingerprint);
use ApacheFields qw(load_json);
use Digest::SHA qw(sha256_hex);

my ($dir,$summary,$mode)=@ARGV;
die 'versions directory, aggregate and mode required' unless @ARGV==3 && $mode=~/^(private|public)$/;
my $panel=index_by('results/twentythird-screen-full.csv','repo');
my $stats=index_by($summary,'repo');
my (@private,@public);
my $n=0;
for my $repo (sort keys %$panel) {
    my $registered=$panel->{$repo};
    my $s=delete $stats->{$repo} or die "missing $repo";
    my @input=rows("$dir/$repo.links");
    die 'link count' unless $registered->{eligible} && @input==$registered->{unique} && @input==$s->{links};
    my $raw=join '',map {join(',',@$_{qw(issue repo parent fix committed)})."\n"} @input;
    die 'link hash' unless sha256_hex($raw) eq $registered->{sha256};
    my (@receipts,@selected,%reason);
    my $last=0;
    for my $l (@input) {
        my ($i)=$l->{issue}=~/-(\d+)$/;
        die 'link order' unless $i>$last;
        $last=$i;
        my $key=fingerprint($l);
        my $r=load_json("$dir/checkpoints/$key.json");
        die 'receipt' unless $r->{key} eq $key && $r->{summary}=~/^[a-f0-9]{64}$/;
        push @receipts,$r;
        $reason{exists $s->{$r->{reason}} ? $r->{reason} : 'unknown'}++;
        $n++;
        next unless $r->{reason} eq 'candidate';
        die 'version' unless $r->{explicit} && exists $r->{revision} && $r->{pages}>0;
        die 'digests' if grep {$r->{$_}!~/^[a-f0-9]{64}$/} qw(detail rest events text);
        my $row=join(',', $l->{issue}, $r->{revision}//'null', $r->{text});
        push @private,$row;
        push @selected,$row;
    }
    die 'response hash' unless fingerprint(\@receipts) eq $s->{receipts};
    die 'reason count' if grep {($reason{$_}//0)!=$s->{$_}} grep {!/^(repo|links|complete|rest|events|receipts|explicit|null)$/} keys %$s;
    die 'total' unless $s->{complete}+$s->{unknown}==@input && @selected==$s->{candidate};
    push @public,join(',',$repo,scalar @selected,sha256_hex(join('',map {"$_\n"} @selected)));
}
die 'registry' unless $n==6625 && @public==18 && !keys %$stats;
if ($mode eq 'private') {
    die 'redirect to a private file' if -t STDOUT;
    print "issue,edited,text\n",map {"$_\n"} @private;
} else {
    print "repo,candidates,sha256\n",map {"$_\n"} @public;
}

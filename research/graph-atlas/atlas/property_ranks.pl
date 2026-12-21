use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use PropertyDiagnostic qw(properties tier);
use ReportChannels qw(observations);
use Digest::SHA qw(sha256_hex);
use Encode qw(encode_utf8);
use JSON::PP qw(decode_json);
use List::Util qw(min);
my ($root)=@ARGV;
die "expected cache" unless @ARGV==1;
my @selected=grep {$_->{properties}} rows('results/property-observations.csv');
my $wrapped=index_by("results/wrapped.csv",'issue');
print "wave,issue,id,pool,package,all_getters,prior,property,without_package,logs_only\n";
for my $s (@selected) {
    my ($w,$q)=@$s{qw(wave issue)};
    die "$q eligibility" unless $wrapped->{$q}{wave} eq $w && $wrapped->{$q}{primary};
    my ($prefix)=split /-/,$q;
    my @pages=glob("$root/$w/jira/$prefix/*.json");
    die "$q pages" unless @pages;
    open my $h,'-|','jq','-c','--arg','id',$q,'.issues[] | select(.key==$id) | .fields.description',@pages or die $!;
    my @lines=<$h>;
    close $h or die $?;
    die "$q record" unless @lines==1;
    my $text=decode_json($lines[0]);
    die "$q fingerprint" unless sha256_hex(encode_utf8($text)) eq $wrapped->{$q}{desc_sha256};
    my ($l,$x)=observations($text);
    my $events=properties($l,$x);
    my $logs=properties($l,[]);
    die "$q channels" unless @$events==$s->{properties} && @$logs==$s->{logs_only}
        && @$l==$s->{logs} && @$x==$s->{headers};
    my $base="whole/results/$w";
    my $a=index_by("$base/all-audit.csv",'issue')->{$q};
    my $b=index_by("whole/results/body/$w/source.csv",'issue')->{$q};
    my $hash=Digest::SHA->new(256);
    my @scores;
    open my $tsv,'-|','xz','-T1','-dc',"$base/methods.tsv.xz" or die $!;
    die "schema" unless <$tsv>=~/^issue\tid\tmethod\tproduction\tprior_score\t/;
    while (<$tsv>) {
        next unless index($_,"$q\t")==0;
        my (undef,$id,$m,$prod,$p)=split /\t/,$_,6;
        $hash->add("$q\t$id\t$m\n");
        my $t=$prod ? tier($m,$events):0;
        push @scores,[$id,$m,$p||0,0+($t==2),0+($t>0),0+($prod && tier($m,$logs)==2)];
    }
    close $tsv or die $?;
    die "$q pool" unless $a->{primary} && @scores==$a->{pool} && @scores==$b->{rows}
        && $a->{manifest} eq $b->{manifest} && $hash->hexdigest eq $b->{order};
    my %targets=map {$_->{method}=>1} grep {$_->{issue} eq $q} rows("$base/targets.tsv.gz");
    my @edits=grep {$targets{$_->[1]}} @scores;
    die "$q mapping" unless keys(%targets)==$a->{gold} && @edits==$a->{gold};
    my @marks=map {my $i=$_; scalar grep {$_->[$i]} @scores} (3,4);
    my @prior;
    for my $e (@edits) {
        my @rank;
        for my $i (2..5) {
            push @rank,scalar grep {$_->[$i]>$e->[$i] || ($_->[$i]==$e->[$i] && $_->[2]>=$e->[2])} @scores;
        }
        push @prior,$rank[0];
        print join(',',$w,$q,$e->[0],scalar(@scores),@marks,@rank),"\n";
    }
    die "$q prior" unless min(@prior)==$a->{initialized};
}

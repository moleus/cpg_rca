use strict;
use warnings FATAL => 'all';
use Test::More;
use File::Temp qw(tempdir);
use File::Path qw(make_path);
use Cwd qw(getcwd);
use FindBin;

my $home=getcwd();
my $tmp=tempdir(CLEANUP=>1);
chdir $tmp or die $!;
my $r="whole/results";
my $w="$r/fifteenth";
my $d="$r/transfer";
make_path('results',$w,$d,"$r/body/fifteenth");
for my $f (qw(transfer/development.csv transfer/cutoffs.csv transfer/policy.json body/fourteenth/source.csv
               body/future/weights.csv any-edit/future/weights.csv)) {
    (my $dir=$f)=~s{/[^/]+$}{};
    make_path("$r/$dir");
    symlink "$home/$r/$f","$r/$f" or die $!;
}
sub save {
    my ($path,@lines)=@_;
    open my $h,'>',$path or die $!;
    print $h join("\n",@lines),"\n";
    close $h or die $!;
}
my @models=qw(supplied initialized flow mass boundary body_mass body_boundary fusion);
my @ids=1..91;
my $hash='1'x64;
save('results/fifteenth-census.csv','issue,repo,parent,java_manifest_sha256,regular_java',map {"$_,example,p,h,1"} @ids);
save('results/fifteenth-overlap.csv','issue,raw,words,source',map {"$_,,,"} @ids);
save("$w/eligibility.csv",'issue,primary,clean,strict6',map {join(',',$_,0+($_==1),1,0+($_==1))} @ids);
save("$w/all-audit.csv",'issue,manifest,parsed,declarations,unmatched,pool,sourceInvocations,siteSource,siteOther,siteUncertain,unvisitedSites,primary,repo,gold,mapped,initialized,supplied,unique,outside',
      map {join(',',$_,'h',1,11,0,11,1,1,0,0,0,0+($_==1),'example',1,1,11,11,1,0)} @ids);
save("$r/body/fifteenth/source.csv",'issue,parent,manifest,rows,files,order','1,p,h,11,1,abc');
save("$d/cases.csv",join(',',qw(issue repo gold mapped unique outside pool registered),@models),
      join(',',1,'example',1,1,1,0,11,11,(11)x8));
my (@top,@groups);
for my $m (@models) {
    for my $i (1..11) {
        push @top,join("\t",1,$m,$i,$i>=10 ? 11 : $i,$i>=10 ? 1 : 11-$i,0+($i==10));
    }
}
for my $m (@models,'registered') {
    push @groups,map {"$_,$m,1,0,0,0,0,0,1"} qw(all example unique single);
    push @groups,"multiple,$m,0,0,0,0,0,0,0";
}
save("$d/groups.csv",'group,model,n,top1,top10,gains,losses,missing,need',@groups);
save("$d/predictions.csv",'issue,model,pool,candidate_order,scores,ahead,tied,cutoff',map {"1,$_,11,abc,$hash,9,2,1"} @models);
sub verify {
    save("$d/top.tsv",join("\t",qw(issue model id rank score target)),@top);
    my $output=qx{$^X "$FindBin::Bin/transfer_check.pl" evaluation 2>&1};
    return ($?,$output);
}
my ($status,$output)=verify();
is($status,0,'tied edit at the boundary is a miss') or diag $output;
like($output,qr/^all,registered,1,0,0,0,0,0,1$/m,'full denominator');
$top[9]=~s/\t11\t1\t1$/\t10\t1\t1/;
($status,$output)=verify();
ok($status && $output=~/supplied tie/,'optimistic tie is rejected');
pop @top;
$top[9]=~s/\t10\t1\t1$/\t11\t1\t1/;
($status,$output)=verify();
ok($status && $output=~/fusion (tie|cutoff)/,'lost rival is rejected');
chdir $home or die $!;
done_testing();
